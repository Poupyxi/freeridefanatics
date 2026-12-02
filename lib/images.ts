import "server-only";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export interface ImageSet { src: string; srcSet?: string; width: number; height: number }

const root = path.join(process.cwd(), "public");
const has = (p: string) => fs.existsSync(path.join(root, p));

/** Empreinte courte du contenu : l'URL change quand l'image change, donc le cache peut être « immutable ». */
const hashes = new Map<string, string>();
function versioned(p: string): string {
  let h = hashes.get(p);
  if (!h) {
    h = crypto.createHash("md5").update(fs.readFileSync(path.join(root, p))).digest("hex").slice(0, 8);
    hashes.set(p, h);
  }
  return `${p}?v=${h}`;
}

/** Résout les variantes WebP produites par optimize-images pour un JPG/PNG public (URLs versionnées). */
export function imageSet(src: string, width: number, height: number): ImageSet;
export function imageSet(src: string, width: number, height: number, nullable: true): ImageSet | null;
export function imageSet(src: string, width: number, height: number, nullable?: boolean): ImageSet | null {
  if (!has(src)) return nullable ? null : { src, width, height };
  if (/\.webp$/i.test(src)) { // fichier déjà en WebP : pas de repli JPG
    const small = src.replace(/(-480)?\.webp$/i, "-480.webp");
    return { src: versioned(src), srcSet: has(small) && small !== src ? `${versioned(small)} 480w, ${versioned(src)} ${width}w` : undefined, width, height };
  }
  const base = src.replace(/\.(jpe?g|png)$/i, "");
  const webp = `${base}.webp`;
  const small = `${base}-480.webp`;
  let srcSet: string | undefined;
  if (has(webp)) srcSet = has(small) ? `${versioned(small)} 480w, ${versioned(webp)} ${width}w` : versioned(webp);
  return { src: versioned(src), srcSet, width, height };
}
