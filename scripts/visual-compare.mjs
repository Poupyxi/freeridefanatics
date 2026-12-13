#!/usr/bin/env node
// Captures pleine page des mêmes vues sur la prod et la preprod (Basic Auth) pour une comparaison visuelle.
// Usage : PREPROD_BASIC_USER=... PREPROD_BASIC_PASSWORD=... node scripts/visual-compare.mjs <dossier>
// N'écrit jamais les identifiants. Bloque la bannière de consentement de la prod pour ne capturer que la page.
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const PROD = "https://ridersfanatics.com";
const PRE = "https://preprod.ridersfanatics.com";
const out = path.resolve(process.argv[2] || "visual-scan");
fs.mkdirSync(out, { recursive: true });

// [nom, chemin prod, chemin preprod, saison preprod]
const pages = [
  ["home", "/", "/", "summer"],
  ["home-winter", "/winter/", "/", "winter"],
  ["riders", "/riders.html", "/riders", "summer"],
  ["riders-winter", "/winter/riders.html", "/riders", "winter"],
  ["rider", "/riders/asa-vermette.html", "/riders/asa-vermette", "summer"],
  ["competitions", "/competitions.html", "/competitions", "summer"],
  ["competitions-winter", "/winter/competitions.html", "/competitions", "winter"],
  ["comp-uci", "/competitions/uci-mtb-world-cup-dh-2026.html", "/competitions/uci-mtb-world-cup-dh-2026", "summer"],
  ["comp-uci-athletes", "/competitions/uci-mtb-world-cup-dh-2026/riders.html", "/competitions/uci-mtb-world-cup-dh-2026/riders", "summer"],
  ["comp-uci-round", "/competitions/uci-mtb-world-cup-dh-2026/rounds/leogang.html", "/competitions/uci-mtb-world-cup-dh-2026/rounds/leogang", "summer"],
  ["comp-hardline", "/competitions/redbull-hardline-2026.html", "/competitions/redbull-hardline-2026", "summer"],
  ["standings", "/standings.html", "/standings", "summer"],
  ["equipment", "/equipment.html", "/equipment", "summer"],
  ["compare", "/compare.html", "/compare", "summer"],
  ["about", "/about.html", "/about", "summer"],
];
const viewports = { desktop: { width: 1440, height: 900 }, mobile: { width: 390, height: 844 } };

const browser = await chromium.launch();
const report = [];
for (const [device, viewport] of Object.entries(viewports)) {
  for (const [site, base] of [["prod", PROD], ["preprod", PRE]]) {
    for (const [name, prodPath, prePath, season] of pages) {
      const context = await browser.newContext({
        // Le .htaccess refuse « HeadlessChrome » (outils de scraping) : user-agent de navigateur ordinaire.
        userAgent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 rf-visual-check",
        viewport, isMobile: device === "mobile", hasTouch: device === "mobile",
        ...(site === "preprod" ? { httpCredentials: { username: process.env.PREPROD_BASIC_USER, password: process.env.PREPROD_BASIC_PASSWORD } } : {}),
      });
      await context.route(/fundingchoicesmessages|googlesyndication|googletagmanager|google-analytics/, (r) => r.abort());
      await context.addInitScript((s) => { try { localStorage.setItem("rf-preprod-home-appearance-v1", s); } catch { /* */ } }, season);
      const page = await context.newPage();
      const target = base + (site === "prod" ? prodPath : prePath);
      let status = 0;
      try {
        const res = await page.goto(target, { waitUntil: "networkidle", timeout: 60000 });
        status = res?.status() ?? 0;
        await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 100)); } window.scrollTo(0, 0); });
        // Bannière de mesure d'audience : refusée, comme le ferait un visiteur.
        await page.locator("button:has-text('Refuse')").first().click({ timeout: 1500 }).catch(() => {});
        await page.addStyleTag({ content: ".fc-consent-root,.fc-dialog-overlay{display:none!important}" }).catch(() => {});
        await page.waitForTimeout(1200);
      } catch (e) { report.push({ device, site, name, error: String(e.message).slice(0, 200) }); }
      const height = await page.evaluate(() => document.documentElement.scrollHeight).catch(() => 0);
      await page.screenshot({ path: path.join(out, `${device}-${name}-${site}.jpg`), fullPage: true, type: "jpeg", quality: 55 }).catch(() => {});
      report.push({ device, site, name, path: site === "prod" ? prodPath : prePath, status, height, title: await page.title().catch(() => "") });
      await context.close();
    }
  }
}
await browser.close();
fs.writeFileSync(path.join(out, "report.json"), JSON.stringify(report, null, 2));
console.log(report.map((r) => `${r.device} ${r.site} ${r.name} ${r.status ?? ""} ${r.height ?? ""} ${r.error ?? ""}`).join("\n"));
