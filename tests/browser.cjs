const assert = require("node:assert/strict");
const http = require("node:http");
const { once } = require("node:events");
const { readFile, mkdir } = require("node:fs/promises");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
const { default: AxeBuilder } = require("@axe-core/playwright");

const types = {
  "index.html": "text/html",
  "app.js": "text/javascript",
  "style.css": "text/css",
  "study.json": "application/json",
  "methodology.md": "text/markdown"
};

async function test() {
  const server = http.createServer(async (request, response) => {
    const file = request.url === "/" ? "index.html" : request.url.slice(1);
    if (!Object.hasOwn(types, file)) return response.writeHead(404).end();
    try {
      const body = await readFile(join("docs", file));
      response.writeHead(200, { "Content-Type": types[file] }).end(body);
    } catch {
      response.writeHead(404).end();
    }
  }).listen(0, "127.0.0.1");
  await once(server, "listening");
  const url = "http://127.0.0.1:" + server.address().port;
  let browser;
  try {
    const executablePath = process.env.INSPECTION_CHROME || undefined;
    browser = await chromium.launch({ executablePath });
    for (const width of [1440, 768, 390]) {
      const context = await browser.newContext({ viewport: { width, height: 1050 }, reducedMotion: "reduce" });
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      const response = await page.goto(url);
      assert.equal(response.status(), 200);
      await page.locator("#finds").waitFor({ state: "visible" });
      assert.equal(await page.locator("#finds").textContent(), "627");
      assert.equal(await page.locator("#gap").textContent(), "7.9 pp");
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      if (process.env.INSPECTION_SCREENSHOTS && width !== 768) {
        await mkdir(process.env.INSPECTION_SCREENSHOTS, { recursive: true });
        await page.screenshot({ path: join(process.env.INSPECTION_SCREENSHOTS, (width === 1440 ? "desktop" : "mobile") + ".png"), fullPage: width === 390 });
      }
      await page.locator("#policy").selectOption("combined:0");
      assert.equal(await page.locator("#finds").textContent(), "691");
      await page.locator("#capacity").selectOption("15");
      await page.locator("#policy").selectOption("chronological:0");
      assert.equal(await page.locator("#delta").textContent(), "0.0");
      await page.locator("#coverage summary").focus();
      await page.keyboard.press("Enter");
      assert.equal(await page.locator("#coverage").getAttribute("open"), "");
      assert.ok(await page.locator("#groups tr").count() > 5);
      const audit = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      assert.deepEqual(audit.violations.map(({ id, nodes }) => ({ id, nodes: nodes.map(({ target }) => target) })), []);
      assert.equal((await page.request.get(url + "/study.json")).status(), 200);
      assert.equal((await page.request.get(url + "/methodology.md")).status(), 200);
      assert.deepEqual(errors, []);
      await context.close();
      console.log(width + "px: controls, coverage, horizontal fit, local links and automated accessibility passed");
    }
    if (process.env.INSPECTION_OFFLINE) {
      const context = await browser.newContext({ offline: true });
      const page = await context.newPage();
      await page.goto(pathToFileURL(process.env.INSPECTION_OFFLINE).href);
      await page.locator("#finds").waitFor({ state: "visible" });
      assert.equal(await page.locator("#finds").textContent(), "627");
      await page.locator("#policy").selectOption("combined:0");
      assert.equal(await page.locator("#finds").textContent(), "691");
      const downloadPromise = page.waitForEvent("download");
      await page.locator("#download-study").click();
      const download = await downloadPromise;
      assert.equal(download.suggestedFilename(), "municipal-inspection-study.json");
      const data = JSON.parse(await readFile(await download.path(), "utf8"));
      assert.equal(data.splits.test.n, 8197);
      await context.close();
      console.log("Offline file: scenario controls and aggregate download passed with network disabled");
    }
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      server.close();
    }
  }
}

test().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
