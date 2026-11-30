import "server-only";
import fs from "node:fs";
import path from "node:path";
import type { Rider } from "@/lib/data/types";
import { imageSet, type ImageSet } from "@/lib/images";
import { normText } from "./text";

/**
 * Vélo de team par défaut : un rider sans équipement lié dans Notion (RiderLink) reçoit
 * l'image du vélo de sa team pour chaque saison, prise dans le dossier Drive « Team bike »
 * (copié par import_images.py dans public/img/team-bikes avec index.json).
 * Les fichiers sont nommés d'après la team, la marque du vélo et l'année.
 */
export interface TeamBike { team: string; year: number; label: string; image: ImageSet }
interface Entry { file: string; label: string; year: number | null }

const DIR = path.join(process.cwd(), "public/img/team-bikes");
let entries: Entry[] | null = null;
function index(): Entry[] {
  if (entries) return entries;
  try { entries = JSON.parse(fs.readFileSync(path.join(DIR, "index.json"), "utf8")) as Entry[]; } catch { entries = []; }
  return entries;
}

// Mots trop génériques pour identifier une team.
const NOISE = new Set(["team", "racing", "factory", "by", "the", "and", "de", "du", "la", "le", "les", "pro", "mtb", "dh", "gravity", "bike", "bikes", "x"]);
const words = (s: string) => normText(s).split(" ").filter((w) => w.length > 1 && !NOISE.has(w) && !/^\d+$/.test(w));

/** Part des mots de la team présents dans le nom du fichier (0 à 1). */
function teamScore(team: string, label: string): number {
  const t = words(team);
  if (!t.length) return 0;
  const l = new Set(words(label));
  const compact = normText(label).replace(/ /g, "");
  const hits = t.filter((w) => l.has(w) || (w.length >= 4 && compact.includes(w))).length;
  return hits / t.length;
}

const yearOf = (season: string | null | undefined) => Number((season ?? "").match(/(?:19|20)\d{2}/)?.[0]) || null;

/** Image du vélo de la team d'un rider pour une saison, ou null. */
export function teamBikeFor(team: string, year: number): TeamBike | null {
  let best: { e: Entry; score: number } | null = null;
  for (const e of index()) {
    if (e.year != null && e.year !== year) continue;
    const score = teamScore(team, e.label) + (e.year === year ? 0.01 : 0);
    if (score >= 0.5 && (!best || score > best.score)) best = { e, score };
  }
  if (!best) return null;
  const image = imageSet(`/img/team-bikes/${best.e.file}`, 1200, 800, true);
  return image ? { team, year, label: best.e.label, image } : null;
}

/**
 * Vélos de team d'un rider sans équipement lié, de la saison la plus récente à la plus ancienne.
 * Saisons : historique Team ↔ Rider de Notion, sinon la team actuelle sur la saison en cours.
 */
export function teamBikes(rider: Rider & { team_history?: { team?: string | null; season?: string | null }[] }, season: number): TeamBike[] {
  if (rider.equipment.length) return [];
  const rows = (rider.team_history ?? [])
    .map((h) => ({ team: h.team ?? "", year: yearOf(h.season) }))
    .filter((h): h is { team: string; year: number } => !!h.team && !!h.year);
  if (!rows.length && rider.team) rows.push({ team: rider.team, year: season });
  const seen = new Set<string>();
  return rows
    .sort((a, b) => b.year - a.year)
    .map((h) => teamBikeFor(h.team, h.year))
    .filter((b): b is TeamBike => !!b && !seen.has(b.image.src) && !!seen.add(b.image.src));
}
