#!/usr/bin/env node
// Après `next build` : écrit dans out/ les reçus lus par les workflows de déploiement
// (versions des sources, santé, sha) et adapte .htaccess / robots pour la préproduction.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";

const root = path.resolve(import.meta.dirname, "..");
const out = path.join(root, "out");
const preprod = process.env.RF_BUILD_ENV === "preprod";
const strict = process.env.RF_REQUIRE_RECEIPTS === "1";
const missing = [];

const sha256 = (files) => {
  const h = crypto.createHash("sha256");
  for (const f of files) h.update(fs.readFileSync(f));
  return h.digest("hex");
};
const put = (name, content) => fs.writeFileSync(path.join(out, name), content);
const copyIf = (from, name) => {
  if (fs.existsSync(from)) fs.copyFileSync(from, path.join(out, name));
  else missing.push(name);
};

// Polices : next/font écrit des chemins relatifs (../media/x.woff2). Un script qui relit les règles CSS depuis une page
// d'URL différente (ex. le rendu « liquid glass ») les résoudrait mal (/media/…) : on les rend absolus.
const cssDir = path.join(out, "_next/static/chunks");
let fontUrls = 0;
for (const f of fs.existsSync(cssDir) ? fs.readdirSync(cssDir).filter((n) => n.endsWith(".css")) : []) {
  const file = path.join(cssDir, f);
  const css = fs.readFileSync(file, "utf8");
  const fixed = css.replaceAll("url(../media/", "url(/_next/static/media/");
  if (fixed !== css) { fs.writeFileSync(file, fixed); fontUrls += css.split("url(../media/").length - 1; }
}

const notionDir = path.join(root, "data/notion");
const notionFiles = ["riders.json", "competitions.json"].map((f) => path.join(notionDir, f));
if (notionFiles.every(fs.existsSync)) put("notion-data-version.txt", sha256(notionFiles) + "\n");
else missing.push("notion-data-version.txt");
copyIf(path.join(notionDir, "sync-metadata.json"), "notion-sync-metadata.json");
copyIf(path.join(root, "pipeline/data/drive/live-images-version.txt"), "drive-images-version.txt");
copyIf(path.join(root, "pipeline/data/drive/live-drive-source-version.txt"), "drive-source-version.txt");
copyIf(path.join(root, "data/deployment-health.json"), "deployment-health.json");

let sha = process.env.GITHUB_SHA ?? "";
if (!sha) { try { sha = execSync("git rev-parse HEAD", { cwd: root }).toString().trim(); } catch { sha = "unknown"; } }
put("deployment-source-sha.txt", sha + "\n");

if (preprod) {
  // Hôte de préproduction, authentification Basic (chemin htpasswd injecté par le workflow), pas de PHP.
  const host = process.env.RF_SITE_URL ?? "https://preprod.ridersfanatics.com";
  let ht = fs.readFileSync(path.join(root, "public/.htaccess"), "utf8");
  ht = ht.replaceAll("https://ridersfanatics.com", host).replace(/RewriteCond %\{HTTP_HOST\} \^www[^\n]*\n/, "");
  ht = ht.replace("RewriteCond %{HTTPS} !=on [OR]", "RewriteCond %{HTTPS} !=on");
  const auth = 'AuthType Basic\nAuthName "RidersFanatics preproduction"\nAuthUserFile __PREPROD_AUTH_FILE__\nRequire valid-user\n\n';
  ht = ht.replace("RewriteEngine On\n", "RewriteEngine On\nRewriteRule ^contact-submit\\.php$ - [R=404,L]\n");
  ht += '\n<IfModule mod_headers.c>\n  Header always set X-Robots-Tag "noindex, nofollow, noarchive"\n</IfModule>\n';
  put(".htaccess", auth + ht);
  fs.rmSync(path.join(out, "contact-submit.php"), { force: true });
}

console.log(`postbuild (${preprod ? "preprod" : "production"}) : ${fontUrls} URLs de polices rendues absolues, reçus écrits${missing.length ? `, absents : ${missing.join(", ")}` : ""}`);
if (strict && missing.length) { console.error("Reçus obligatoires manquants."); process.exit(1); }
