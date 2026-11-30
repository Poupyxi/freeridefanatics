import "server-only";
import fs from "node:fs";
import path from "node:path";
import { imageSet } from "@/lib/images";
import { slugify } from "./text";

/**
 * Logo d'une team (dossier Drive « Team logo », copié dans public/img/teams/<slug>.webp),
 * même clé que team_identity_html de build.py. `negative` : logo clair à inverser sur fond blanc,
 * d'après le drive-logo-manifest.json du pipeline.
 */
export interface TeamLogo { src: string; negative: boolean }

let negatives: Set<string> | null = null;
function negativeKeys(): Set<string> {
  if (negatives) return negatives;
  negatives = new Set();
  try {
    const manifest = JSON.parse(fs.readFileSync(path.join(process.cwd(), "pipeline/data/drive-logo-manifest.json"), "utf8"));
    for (const item of manifest?.logos?.teams ?? []) if (item?.negative_on_light === true && typeof item.key === "string") negatives.add(item.key);
  } catch { /* manifeste absent (dev local) : aucun logo inversé */ }
  return negatives;
}

export function teamLogo(team: string | null | undefined): TeamLogo | null {
  if (!team) return null;
  const key = slugify(team);
  const image = key ? imageSet(`/img/teams/${key}.webp`, 88, 88, true) : null;
  return image ? { src: image.src, negative: negativeKeys().has(key) } : null;
}
