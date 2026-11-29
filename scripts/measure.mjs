#!/usr/bin/env node
// Mesure le poids de chargement initial (HTML + CSS + JS + polices + JSON de données) de pages types.
//   node scripts/measure.mjs http://localhost:8127 [/chemin ...]
// Les tailles gzip/brotli sont celles qu'un serveur qui compresse enverrait (le serveur de test ne compresse pas).
import zlib from "node:zlib";

const base = process.argv[2] ?? "http://localhost:8127";
const pages = process.argv.slice(3).length ? process.argv.slice(3) : ["/", "/riders", "/riders/loic-bruni", "/standings", "/equipment", "/competitions/uci-mtb-world-cup-dh-2026"];
const kb = (n) => (n / 1024).toFixed(1).padStart(7);
const sizes = (buf) => ({ raw: buf.length, gz: zlib.gzipSync(buf, { level: 9 }).length, br: zlib.brotliCompressSync(buf).length });
const get = async (u) => { const r = await fetch(new URL(u, base)); return { status: r.status, buf: Buffer.from(await r.arrayBuffer()), type: r.headers.get("content-type") ?? "" }; };

console.log("page".padEnd(46), "HTML", "  JS   ", " CSS   ", "FONTS ", "DATA  ", "TOTAL(gz)", "requêtes");
const seen = new Map();
for (const page of pages) {
  const html = await get(page);
  const text = html.buf.toString("utf8");
  const urls = new Set();
  for (const m of text.matchAll(/<script[^>]+src="([^"]+)"/g)) urls.add(m[1]);
  for (const m of text.matchAll(/<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"/g)) urls.add(m[1]);
  for (const m of text.matchAll(/<link[^>]+href="([^"]+\.woff2)"/g)) urls.add(m[1]);
  for (const m of text.matchAll(/<link[^>]+rel="preload"[^>]+href="([^"]+\.(?:css|js|woff2))"/g)) urls.add(m[1]);
  // JSON lus par le gabarit quand il n'est pas inline
  if (/^\/riders$|^\/standings$|^\/competitions$/.test(page)) urls.add(page === "/riders" ? "/data/riders/index.json" : "/data/competitions/index.json");
  if (/^\/standings$/.test(page)) urls.add("/data/competitions/uci-mtb-world-cup-dh-2026.json");
  const t = { js: 0, css: 0, font: 0, data: 0 }; let n = 1;
  for (const u of urls) {
    if (!seen.has(u)) { const r = await get(u); seen.set(u, r.status === 200 ? sizes(r.buf) : null); }
    const s = seen.get(u); if (!s) continue; n++;
    const k = /\.js(\?|$)/.test(u) ? "js" : /\.css(\?|$)/.test(u) ? "css" : /\.woff2/.test(u) ? "font" : "data";
    t[k] += s.br;
  }
  const h = sizes(html.buf);
  console.log(page.padEnd(46), kb(h.br), kb(t.js), kb(t.css), kb(t.font), kb(t.data), kb(h.br + t.js + t.css + t.font + t.data).padStart(9), String(n).padStart(8));
}
console.log("\ntailles en Ko, compressées Brotli (1ʳᵉ visite, cache vide)");
