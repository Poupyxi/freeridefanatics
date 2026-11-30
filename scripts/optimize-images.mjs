#!/usr/bin/env node
// Variantes WebP responsives (remplace optimize_images.py) : <nom>.webp et <nom>-480.webp (si > 480 px).
// Une variante n'est gardée que si elle est plus légère que l'original ; régénérée si la source est plus récente.
import fs from "node:fs";
import path from "node:path";
import sharp from "sharp";

const root = path.resolve(import.meta.dirname, "../public/img");
// drive-library is a raw mirror of the Drive folder that no page references: optimizing its
// ~2,700 originals took longer than the whole deploy timeout.
const SKIP = new Set(["reveal", "drive-library"]);
let made = 0, skipped = 0;

async function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (!SKIP.has(e.name)) await walk(p); continue; }
    if (!/\.(jpe?g|png)$/i.test(e.name)) continue;
    const base = p.replace(/\.(jpe?g|png)$/i, "");
    const src = fs.statSync(p);
    const png = /\.png$/i.test(e.name);
    const meta = await sharp(p).metadata();
    const jobs = [[`${base}.webp`, null]];
    if ((meta.width ?? 0) > 480) jobs.push([`${base}-480.webp`, 480]);
    for (const [out, width] of jobs) {
      if (fs.existsSync(out) && fs.statSync(out).mtimeMs >= src.mtimeMs) { skipped++; continue; }
      let img = sharp(p);
      if (width) img = img.resize({ width });
      const buf = await img.webp(png ? { lossless: true } : { quality: 84, effort: 6 }).toBuffer();
      if (buf.length < src.size) { fs.writeFileSync(out, buf); made++; }
      else if (fs.existsSync(out)) fs.rmSync(out);
    }
  }
}
await walk(root);
console.log(`images: ${made} variantes créées, ${skipped} à jour`);
