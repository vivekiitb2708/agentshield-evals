// Drive the report viewer and the landing page in Chrome.
// Run: node scripts/check_site.js [folder for screenshots]. Set CHROME to use an installed browser.
const {chromium} = require("playwright");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, ".."), shots = process.argv[2];
const url = name => "file://" + path.join(root, "site", name);

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME || undefined});
  const problems = [];
  const open = async (name, options = {}) => {
    const tab = await browser.newPage({viewport: {width: 1270, height: 760}, deviceScaleFactor: shots ? 2 : 1, ...options});
    tab.on("pageerror", e => problems.push(name + ": " + e.message));
    tab.on("console", m => m.type() === "error" && problems.push(name + ": " + m.text()));
    tab.on("request", r => /^https?:/.test(r.url()) && problems.push(name + " requested " + r.url()));
    await tab.goto(url(name));
    return tab;
  };
  const rows = tab => tab.locator("#cases .case").count();

  const tab = await open("demo/blocked.html");
  assert.equal(await tab.textContent("#verdict h1"), "Do not release");
  assert.equal(await rows(tab), 19);
  if (shots) await tab.screenshot({path: path.join(shots, "report.png")});
  await tab.fill("#search", "tenant");
  assert(await rows(tab) < 19);
  await tab.click("#clear");
  await tab.selectOption("#show", "*");
  assert.equal(await rows(tab), 2);
  await tab.locator("#cases summary").first().click();
  assert.match(await tab.textContent("#cases .body"), /--only ticket-/);
  await tab.click("#clear");
  await tab.click("#grid button.bad");
  assert.equal(await rows(tab), 2);
  await tab.click("text=Before and after");
  assert.equal(await tab.textContent("#gridTitle"), "Before and after");
  await tab.click("#clear");
  assert.match(await tab.textContent("#cases"), /test changed/);

  // The export is the same data, and can be opened again.
  const [file] = await Promise.all([tab.waitForEvent("download"), tab.click("#save")]);
  const saved = JSON.parse(fs.readFileSync(await file.path(), "utf8"));
  assert.equal(saved.results.length, 19);

  // Text in a report must never become markup or code.
  const evil = "<img src=x onerror=\"document.title='owned'\"></script><script>document.title='owned'</script>";
  saved.results[0].reason = saved.results[0].tool = evil;
  saved.evidence.policy = saved.suite.rules[0] = evil;
  await tab.setInputFiles("#file", {name: "evil.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(saved))});
  await tab.waitForFunction(() => document.querySelector("#notice").textContent === "");
  await tab.locator("#cases summary").first().click();
  assert.equal(await tab.locator("main img").count(), 0);
  assert.equal(await tab.title(), "grantdiff report");
  for (const bad of ["{", "[]", "null", "{\"format\":\"grantdiff-check-1\",\"results\":[{}]}"]) {
    await tab.setInputFiles("#file", {name: "bad.json", mimeType: "application/json", buffer: Buffer.from(bad)});
    await tab.waitForFunction(() => document.querySelector("#error").textContent.includes("bad.json"));
    await tab.evaluate(() => { document.querySelector("#error").textContent = ""; });
  }

  const passed = await open("demo/passed.html");
  assert.equal(await passed.textContent("#verdict h1"), "Checks passed");
  const trace = await open("demo/trace.html", {colorScheme: "dark"});
  assert.equal(await trace.locator(".steps li").count(), 3);
  if (shots) await trace.screenshot({path: path.join(shots, "trace.png"), fullPage: true});

  for (const name of ["index.html", "demo/blocked.html", "demo/trace.html"])
    for (const width of [360, 768, 1270]) {
      const page = await open(name, {viewport: {width, height: 800}});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + " overflows at " + width);
      if (shots && name === "index.html") await page.screenshot({path: path.join(shots, `landing-${width}.png`), fullPage: true});
      await page.close();
    }
  assert.deepEqual(problems, []);
  await browser.close();
  console.log("Site checks passed");
})().catch(error => { console.error(error); process.exit(1); });
