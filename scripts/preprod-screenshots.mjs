#!/usr/bin/env node
// Captures d'écran de la preprod protégée (Basic Auth) après un déploiement, pour une revue visuelle.
// Usage : RF_SHOTS_URL=https://preprod... PREPROD_BASIC_USER=... PREPROD_BASIC_PASSWORD=... node scripts/preprod-screenshots.mjs <dossier>
// Écrit des PNG et report.json : images cassées, erreurs console et réseau par page. N'écrit jamais les identifiants.
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const base = (process.env.RF_SHOTS_URL || "https://preprod.ridersfanatics.com").replace(/\/$/, "");
const out = path.resolve(process.argv[2] || "preprod-shots");
const slugs = (process.env.RF_SHOTS_RIDERS || "").split(",").filter(Boolean);
fs.mkdirSync(out, { recursive: true });

const pages = ["/", "/riders", "/standings", "/equipment", "/competitions", "/compare", ...slugs.map((s) => `/riders/${s}`)];
const viewports = {
  desktop: { viewport: { width: 1366, height: 900 } },
  mobile: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 },
};

const browser = await chromium.launch();
const report = [];
for (const [device, opts] of Object.entries(viewports)) {
  const context = await browser.newContext({
    ...opts,
    // Le .htaccess refuse « HeadlessChrome » (outils de scraping) : user-agent de navigateur ordinaire.
    userAgent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 rf-visual-check",
    httpCredentials: { username: process.env.PREPROD_BASIC_USER, password: process.env.PREPROD_BASIC_PASSWORD },
  });
  for (const p of pages) {
    const page = await context.newPage();
    const errors = [];
    page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text().slice(0, 200)}`); });
    page.on("pageerror", (e) => errors.push(`js: ${String(e.message).slice(0, 200)}`));
    page.on("response", (r) => { if (r.status() >= 400) errors.push(`${r.status()} ${new URL(r.url()).pathname}`); });
    let status = 0;
    try {
      const res = await page.goto(base + p, { waitUntil: "networkidle", timeout: 45000 });
      status = res?.status() ?? 0;
      // Fait défiler pour déclencher le lazy-loading et le menu glass des pages rider.
      await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); } window.scrollTo(0, 0); });
      await page.waitForTimeout(800);
    } catch (e) { errors.push(`goto: ${String(e.message).slice(0, 200)}`); }
    const info = await page.evaluate(() => ({
      title: document.title,
      brokenImages: [...document.images].filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.currentSrc || i.src).slice(0, 20),
      images: document.images.length,
      overflowX: document.documentElement.scrollWidth > window.innerWidth,
    })).catch(() => ({}));
    const name = `${device}${p === "/" ? "-home" : p.replace(/\//g, "-")}`;
    await page.screenshot({ path: path.join(out, `${name}.png`), fullPage: false }).catch(() => {});
    if (p.startsWith("/riders/")) {
      // Vue au milieu de la page : c'est là que le menu glass flotte au-dessus du contenu.
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight / 3));
      await page.waitForTimeout(600);
      await page.screenshot({ path: path.join(out, `${name}-scrolled.png`) }).catch(() => {});
    }
    report.push({ device, path: p, status, ...info, errors: [...new Set(errors)].slice(0, 30) });
    await page.close();
  }
  await context.close();
}
await browser.close();
fs.writeFileSync(path.join(out, "report.json"), JSON.stringify(report, null, 2));
for (const r of report) console.log(`${r.device.padEnd(7)} ${String(r.status).padEnd(4)} ${r.path} images=${r.images ?? "?"} cassées=${r.brokenImages?.length ?? "?"} erreurs=${r.errors.length}${r.overflowX ? " DÉBORDEMENT-X" : ""}`);
