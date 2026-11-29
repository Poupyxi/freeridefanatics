import "server-only";
import fs from "node:fs";
import path from "node:path";
import { normText, slugify } from "./text";
import { canonicalProduct } from "./equipment";

/**
 * Résolution de la photo d'un équipement (port de has_equip_photo, build.py).
 * Notion stocke la référence commerciale, tandis que les fichiers Drive peuvent contenir une couleur, un réglage ou une année :
 * on essaie le nom canonique du site, le nom brut de Notion, une variante propre au rider (`<slug>--<rider>`),
 * le modèle sans le nom du rider, puis une correspondance approchée (même catégorie et marque, au moins 2 mots de modèle communs).
 */
const DIR = path.join(process.cwd(), "public/img/equipment");
const EXTS = [".webp", ".jpg", ".jpeg", ".png"];
let files: Map<string, string> | null = null; // "slug.ext" (minuscule) -> nom de fichier réel

function index(): Map<string, string> {
  if (files) return files;
  files = new Map();
  if (fs.existsSync(DIR)) for (const f of fs.readdirSync(DIR)) if (EXTS.includes(path.extname(f).toLowerCase())) files.set(f.toLowerCase(), f);
  return files;
}

/** Retire le nom du rider d'un libellé de produit (equipment_model_without_rider). */
export function modelWithoutRider(model: string | null, riderName = ""): string {
  let m = (model ?? "").replace(/ /g, " ").replace(/\s+/g, " ").trim();
  const parts = riderName.split(/\s+/).filter(Boolean);
  if (!m || !parts.length) return m;
  const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  for (const ordered of [parts, [...parts].reverse()]) m = m.replace(new RegExp(ordered.map(esc).join("[\\s._-]+"), "gi"), " ");
  return m.replace(/\s+/g, " ").replace(/^[\s_\-.,]+|[\s_\-.,]+$/g, "");
}

const tokens = (s: string) => new Set(s.split("-").filter(Boolean));

export function equipmentPhotoFile(category: string, brand: string | null, mainModel: string, riderSlug = "", riderName = ""): string | null {
  const idx = index();
  const b = brand ?? "";
  const clean = modelWithoutRider(mainModel, riderName);
  const identities: [string, string][] = [[b, mainModel]];
  if (clean && clean !== mainModel) identities.push([b, clean]);

  const slugs: string[] = [];
  for (const [ib, im] of identities) {
    const [cb, cm] = canonicalProduct(category, ib, im);
    slugs.push(slugify(`${category} ${ib} ${im}`), slugify(`${category} ${cb} ${cm}`));
  }
  for (const slug of new Set(slugs)) {
    if (riderSlug) for (const ext of EXTS) { const f = idx.get(`${slug}--${riderSlug}${ext}`); if (f) return f; }
    for (const ext of EXTS) { const f = idx.get(`${slug}${ext}`); if (f) return f; }
  }

  // Correspondance approchée : même catégorie et marque, au moins deux mots de modèle en commun.
  const comparison = clean || mainModel;
  const [cb, cm] = canonicalProduct(category, b, comparison);
  const desired = tokens(slugify(`${category} ${cb} ${cm}`));
  const categoryTokens = tokens(slugify(category));
  const brandTokens = new Set(normText(b).split(" ").filter(Boolean));
  const modelTokens = new Set(normText(comparison).split(" ").filter(Boolean));
  const byStem = new Map<string, { score: [number, number, number]; file: string }>();
  for (const [, file] of idx) {
    const ext = path.extname(file).toLowerCase();
    const stem = path.basename(file, path.extname(file));
    if (stem.endsWith("-480")) continue;
    const t = tokens(stem.toLowerCase());
    if (![...categoryTokens].every((x) => t.has(x)) || ![...brandTokens].every((x) => t.has(x))) continue;
    const candidate = new Set([...t].filter((x) => !categoryTokens.has(x) && !brandTokens.has(x)));
    // un amortisseur « air » et un « coil » ne sont pas interchangeables
    if ((modelTokens.has("air") && candidate.has("coil")) || (modelTokens.has("coil") && candidate.has("air"))) continue;
    const overlap = [...candidate].filter((x) => modelTokens.has(x)).length;
    if (overlap < Math.min(2, modelTokens.size)) continue;
    const coverage = overlap / Math.max(1, Math.min(candidate.size, modelTokens.size));
    const union = new Set([...t, ...desired]);
    const unionScore = [...t].filter((x) => desired.has(x)).length / Math.max(1, union.size);
    const extScore = { ".webp": 3, ".jpg": 2, ".jpeg": 1, ".png": 0 }[ext] ?? 0;
    const prev = byStem.get(stem);
    const better = !prev || coverage > prev.score[0] || (coverage === prev.score[0] && (unionScore > prev.score[1] || (unionScore === prev.score[1] && extScore > prev.score[2])));
    if (better) byStem.set(stem, { score: [coverage, unionScore, extScore], file });
  }
  const ranked = [...byStem.values()].sort((a, c) => c.score[0] - a.score[0] || c.score[1] - a.score[1] || c.score[2] - a.score[2]);
  if (!ranked.length) return null;
  // Refuse les correspondances ambiguës (même score sémantique).
  return ranked.length === 1 || ranked[0].score[0] !== ranked[1].score[0] || ranked[0].score[1] !== ranked[1].score[1] ? ranked[0].file : null;
}
