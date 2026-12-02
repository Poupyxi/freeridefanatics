#!/usr/bin/env node
// Variantes WebP responsives (remplace optimize_images.py) : <nom>.webp et <nom>-480.webp (si > 480 px).
// Une variante n'est gardée que si elle est plus légère que l'original.
// Cache par contenu (RF_IMAGE_CACHE, défaut .cache/webp) : une image déjà convertie n'est jamais réencodée,
// même si sa date change (copie depuis le pipeline, nouveau runner de CI). Conversions en parallèle.
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import sharp from "sharp";

const root = path.resolve(import.meta.dirname, "../public/img");
const cacheDir = path.resolve(process.env.RF_IMAGE_CACHE || path.join(import.meta.dirname, "../.cache/webp"));
const SKIP = new Set(["reveal", "drive-library"]);
const VERSION = "v1"; // à changer si les réglages d'encodage changent
fs.mkdirSync(cacheDir, { recursive: true });
let made = 0, cached = 0, kept = 0;

function list(dir, acc = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (!SKIP.has(e.name)) list(p, acc); }
    else if (/\.(jpe?g|png)$/i.test(e.name)) acc.push(p);
  }
  return acc;
}

async function convert(p) {
  const data = fs.readFileSync(p);
  const hash = crypto.createHash("sha1").update(VERSION).update(data).digest("hex");
  const base = p.replace(/\.(jpe?g|png)$/i, "");
  const png = /\.png$/i.test(p);
  const metaFile = path.join(cacheDir, `${hash}.json`);
  let meta = fs.existsSync(metaFile) ? JSON.parse(fs.readFileSync(metaFile, "utf8")) : null;
  if (!meta) { const m = await sharp(data).metadata(); meta = { width: m.width ?? 0 }; }
  const jobs = [[`${base}.webp`, null, `${hash}.webp`]];
  if (meta.width > 480) jobs.push([`${base}-480.webp`, 480, `${hash}-480.webp`]);
  for (const [out, width, key] of jobs) {
    const hit = path.join(cacheDir, key);
    const none = `${hit}.none`; // variante plus lourde que l'original : on ne la garde pas
    if (fs.existsSync(hit)) { fs.copyFileSync(hit, out); cached++; continue; }
    if (fs.existsSync(none)) { if (fs.existsSync(out)) fs.rmSync(out); kept++; continue; }
    let img = sharp(data);
    if (width) img = img.resize({ width });
    const buf = await img.webp(png ? { lossless: true, effort: 4 } : { quality: 84, effort: 4 }).toBuffer();
    if (buf.length < data.length) { fs.writeFileSync(hit, buf); fs.writeFileSync(out, buf); made++; }
    else { fs.writeFileSync(none, ""); if (fs.existsSync(out)) fs.rmSync(out); kept++; }
  }
  fs.writeFileSync(metaFile, JSON.stringify(meta));
}

const files = list(root);
const queue = [...files];
const workers = Math.max(2, Math.min(8, os.availableParallelism?.() ?? os.cpus().length));
sharp.concurrency(1); // le parallélisme vient des workers ci-dessous
await Promise.all(Array.from({ length: workers }, async () => { while (queue.length) await convert(queue.shift()); }));
console.log(`images: ${files.length} sources, ${made} variantes créées, ${cached} depuis le cache, ${kept} originaux gardés (plus légers)`);
