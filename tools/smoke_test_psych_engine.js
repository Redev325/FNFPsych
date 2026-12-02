#!/usr/bin/env node
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

(async () => {
  const file = path.resolve(process.argv[2] || "Psych Engine.html");
  if (!fs.existsSync(file)) throw new Error("Missing standalone HTML: " + file);
  const browser = await chromium.launch({
    headless: true,
    args: ["--allow-file-access-from-files", "--enable-webgl", "--ignore-gpu-blocklist",
      "--use-gl=angle", "--use-angle=swiftshader", "--autoplay-policy=no-user-gesture-required",
      "--disable-dev-shm-usage"]
  });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const errors = [], external = [];
  page.on("pageerror", e => errors.push("pageerror: " + e.message));
  page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text()); });
  page.on("request", r => { if (/^https?:/i.test(r.url())) external.push(r.url()); });
  page.on("requestfailed", r => errors.push("requestfailed: " + r.url() + " " + (r.failure()?.errorText || "")));
  try {
    await page.goto(pathToFileURL(file).href, { waitUntil: "domcontentloaded", timeout: 180000 });
    await page.waitForFunction(() => window.__PSYCH_ASSETS_READY === true, { timeout: 45000 });
    await page.waitForSelector("#openfl-content canvas", { timeout: 150000 });
    const initial = await page.evaluate(() => ({
      assets: window.__PSYCH_ASSET_COUNT,
      requests: window.__PSYCH_ASSET_REQUESTS.length,
      missing: window.__PSYCH_MISSING_ASSETS.slice(0, 30),
      requestSamples: window.__PSYCH_ASSET_REQUESTS.slice(0, 20),
      canvas: !!document.querySelector("#openfl-content canvas")
    }));
    console.log("INITIAL_RUNTIME " + JSON.stringify(initial));
    if (!initial.canvas || initial.assets < 100) throw new Error("Canvas or embedded asset registry is missing");

    // Advance past the title intro, enter the main menu, then launch Story Mode.
    for (let i = 0; i < 7; i++) {
      await page.keyboard.press("Enter");
      await page.waitForTimeout(1400);
    }
    await page.keyboard.press("A");
    await page.keyboard.press("S");
    await page.keyboard.press("W");
    await page.keyboard.press("D");
    await page.waitForTimeout(10000);

    const game = await page.evaluate(() => {
      const req = window.__PSYCH_ASSET_REQUESTS;
      const song = req.filter(x => /assets\/songs\/[^/]+\/(Inst|Voices)/i.test(x.key || ""));
      return {
        canvas: !!document.querySelector("#openfl-content canvas"),
        requests: req.length,
        songRequests: song.length,
        songSamples: song.slice(-12),
        audioStarts: window.__PSYCH_AUDIO_STARTS(),
        mediaPlays: window.__PSYCH_MEDIA_PLAYS(),
        missing: window.__PSYCH_MISSING_ASSETS.slice(0, 50)
      };
    });
    console.log("GAMEPLAY_RUNTIME " + JSON.stringify(game));
    console.log("BROWSER_ERRORS " + JSON.stringify(errors.slice(0, 80)));
    console.log("EXTERNAL_REQUESTS " + JSON.stringify(external.slice(0, 20)));
    if (external.length) throw new Error("Offline runtime made HTTP(S) requests");
    if (!game.canvas) throw new Error("Game canvas disappeared");
    if (!game.songRequests) throw new Error("No song audio assets requested after menu input");
    if (!game.audioStarts && !game.mediaPlays) throw new Error("No audio playback started");
    if (game.missing.length) throw new Error("Embedded assets were missing: " + game.missing.join(", "));
    if (errors.length) throw new Error("Browser reported runtime errors");
    await page.screenshot({ path: "psych-engine-smoke-test.png", fullPage: true });
    console.log("SMOKE_TEST_PASS");
  } finally {
    await browser.close();
  }
})().catch(e => {
  console.error("SMOKE_TEST_FAIL " + (e.stack || e));
  process.exit(1);
});
