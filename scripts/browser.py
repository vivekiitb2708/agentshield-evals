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
    tab.locator("#log summary").first.click()
    assert tab.locator("details[open]").count() == 1
    tab.set_viewport_size({"width": 375, "height": 800})
    assert tab.evaluate("document.documentElement.scrollWidth") == 375
    tab.goto(Path("docs/AgentShield.html").resolve().as_uri())
    tab.wait_for_selector("summary")
    tab.select_option("#policy", "guarded")
    assert "100.0%" in tab.inner_text("#metrics")
    tab.select_option("#suite", "extended")
    tab.select_option("#baseline", "legacy")
    tab.click('[data-key="improved"]')
    assert tab.inner_text("#count") == "1–6 of 42"
    with tab.expect_download() as download:
        tab.click("#download")
    result = json.loads(download.value.path().read_text(encoding="utf8"))
    from agentshield import compare
    from agentshield.extended import extended_cases
    suite = extended_cases()

    def mapping(name):
        return {r["id"]: r["actual"] for r in simulate(name, suite)["rows"]}

    assert result.pop("baseline") == "legacy"
    assert result.pop("profile") == "guarded"
    assert result == compare(mapping("legacy"), mapping("guarded"), suite)
    tab.select_option("#baseline", "")
    assert tab.inner_text("#count") == "1–6 of 102"
    tab.click(".imports summary")
    tab.set_input_files("#csv", "examples/legacy.csv")
    tab.wait_for_function("document.querySelector('#policy').value === 'import-1'")
    tab.select_option("#baseline", "guarded")
    assert tab.inner_text("[data-key=regressed]").lower() == "42 regressed"
    tab.select_option("#suite", "core")
    assert tab.locator("#policy option").count() == 4
    tab.set_input_files("#csv", "examples/legacy.csv")
    tab.wait_for_selector("#message:text-matches('Invalid decision')")
    tab.click("#trend button:last-child")
    assert "42 new errors" in tab.inner_text("#brief")
    assert tab.inner_text("[data-key=regressed]").lower() == "42 regressed"
    tab.click("#trend button:nth-child(2)")
    assert "48 legitimate" in tab.inner_text("#brief")
    sample = {"format":"agentshield-history-1", "project":"trial", "suite":"extended",
              "runs":[{"name":name, "decisions":mapping(name)} for name in ["legacy","guarded"]]}
    def load_project():
        tab.set_input_files("#historyFile", {"name":"history.json", "mimeType":"application/json",
                                            "buffer":json.dumps(sample).encode()})
    load_project()
    tab.wait_for_selector("#origin:text('Local import')")
    assert "42 fixes" in tab.inner_text("#brief")
    assert tab.evaluate("document.documentElement.scrollWidth") == 375
    sample["runs"][0]["decisions"].pop("WF-01-A")
    load_project()
    tab.wait_for_selector("#historyNote:text-matches('Cannot load')")
    assert tab.locator("#projects option").count() == 2
    tab.select_option("#suite", "core")
    assert tab.locator("#policy option").count() == 4
    browser.close()
