#!/usr/bin/env node
// Scan avant bascule : chaque URL du sitemap de la prod est demandée sur la preprod (Basic Auth),
// redirections suivies, et comparée à la prod (statut, titre, h1, description, canonical).
// Usage : PREPROD_BASIC_USER=... PREPROD_BASIC_PASSWORD=... node scripts/url-scan.mjs <dossier>
// Lecture seule sur les deux sites. N'écrit jamais les identifiants.
import fs from "node:fs";
import path from "node:path";

const PROD = "https://ridersfanatics.com";
const PRE = "https://preprod.ridersfanatics.com";
const out = path.resolve(process.argv[2] || "url-scan");
fs.mkdirSync(out, { recursive: true });
const auth = "Basic " + Buffer.from(`${process.env.PREPROD_BASIC_USER}:${process.env.PREPROD_BASIC_PASSWORD}`).toString("base64");

const text = (s) => (s || "").replace(/<[^>]+>/g, " ").replace(/&amp;/g, "&").replace(/&#39;|&#x27;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, " ").trim();
const meta = (html, name) => text((html.match(new RegExp(`<meta[^>]+name=["']${name}["'][^>]*content=["']([^"']*)`, "i")) || [])[1]);
function parse(html) {
  return {
    title: text((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1]),
    h1: text((html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1]),
    description: meta(html, "description"),
    canonical: ((html.match(/<link[^>]+rel=["']canonical["'][^>]*href=["']([^"']*)/i) || [])[1] || "").replace(PROD, "").replace(PRE, ""),
  };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function get(base, p, headers = {}) {
  try {
    // En-têtes de navigateur : la garde anti-scraping (_guard.php) compte alors 1 point par page au lieu de 4.
    const init = { headers: { "user-agent": "rf-url-scan", accept: "text/html", "accept-language": "en", ...headers }, redirect: "follow" };
    let res = await fetch(base + p, init);
    // Limite par IP atteinte sur les fiches riders / équipement : on attend la fenêtre suivante (au plus 3 fois).
    for (let i = 0; i < 3 && res.status === 429; i++) {
      await sleep(Math.min(65, Number(res.headers.get("retry-after")) || 30) * 1000);
      res = await fetch(base + p, init);
    }
    const html = (res.headers.get("content-type") || "").includes("html") ? await res.text() : "";
    return { status: res.status, final: res.url.replace(base, ""), redirected: res.redirected, ...parse(html) };
  } catch (e) {
    return { status: 0, error: String(e.message).slice(0, 160) };
  }
}

// /sitemap.xml est un index de sitemaps (un par type de page) ; l'ancien format était un seul <urlset>.
const locs = (xml) => [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
const root = await (await fetch(PROD + "/sitemap.xml")).text();
const pages = root.includes("<sitemapindex")
  ? (await Promise.all(locs(root).map(async (u) => locs(await (await fetch(u)).text())))).flat()
  : locs(root);
const urls = pages.map((u) => u.replace(PROD, ""));
const rows = [];
let next = 0;
await Promise.all(Array.from({ length: 6 }, async () => {
  while (next < urls.length) {
    const p = urls[next++];
    const [prod, pre] = await Promise.all([get(PROD, p), get(PRE, p, { authorization: auth })]);
    rows.push({ path: p, prod, pre });
  }
}));
rows.sort((a, b) => a.path.localeCompare(b.path));
fs.writeFileSync(path.join(out, "report.json"), JSON.stringify(rows, null, 1));

const norm = (s) => (s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const section = (title, list, fmt) => `\n## ${title} (${list.length})\n\n` + (list.length ? list.map(fmt).join("\n") : "_aucune_") + "\n";
const broken = rows.filter((r) => r.pre.status !== 200);
const ok = rows.filter((r) => r.pre.status === 200);
const group = (p) => p.split("/").slice(0, 3).join("/").replace(/\.html$/, "").replace(/\/[a-z0-9-]+$/, (m) => (p.split("/").length > 2 ? "/*" : m));
const summary = {};
for (const r of rows) {
  const g = group(r.path);
  summary[g] ??= { total: 0, ok: 0 };
  summary[g].total++;
  if (r.pre.status === 200) summary[g].ok++;
}
let md = `# Scan prod → preprod\n\n${rows.length} URL du sitemap de la prod, ${ok.length} répondent 200 sur la preprod (après redirections).\n\n| Groupe | URL | 200 sur preprod |\n|---|---|---|\n`;
md += Object.entries(summary).map(([g, s]) => `| ${g} | ${s.total} | ${s.ok} |`).join("\n") + "\n";
md += section("Erreurs sur la preprod", broken, (r) => `- \`${r.path}\` → ${r.pre.status} ${r.pre.final || ""} ${r.pre.error || ""}`);
md += section("Titre différent", ok.filter((r) => norm(r.prod.title) !== norm(r.pre.title)), (r) => `- \`${r.path}\`\n  - prod : ${r.prod.title}\n  - preprod : ${r.pre.title}`);
md += section("H1 différent", ok.filter((r) => norm(r.prod.h1) !== norm(r.pre.h1)), (r) => `- \`${r.path}\`\n  - prod : ${r.prod.h1}\n  - preprod : ${r.pre.h1 || "(aucun h1 dans le HTML)"}`);
md += section("Description manquante sur la preprod", ok.filter((r) => r.prod.description && !r.pre.description), (r) => `- \`${r.path}\``);
md += section("Canonical manquant sur la preprod", ok.filter((r) => r.prod.canonical && !r.pre.canonical), (r) => `- \`${r.path}\``);
fs.writeFileSync(path.join(out, "report.md"), md);
console.log(md.split("\n## ")[0]);
console.log(`erreurs: ${broken.length}`);
