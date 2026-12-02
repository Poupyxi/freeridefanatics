import "server-only";
import fs from "node:fs";
import path from "node:path";
import type { Rider } from "@/lib/data/types";
import { imageSet, type ImageSet } from "@/lib/images";
import { normText } from "./text";
import { teamLogo, type TeamLogo } from "./team-logo";

/**
 * Vélo de team par défaut : un rider sans équipement lié dans Notion (RiderLink) reçoit
 * l'image du vélo de sa team pour chaque saison, prise dans le dossier Drive « Team bike »
 * (copié par import_images.py dans public/img/team-bikes avec index.json).
 * Les fichiers sont nommés d'après la team, la marque du vélo et l'année.
 */
export interface TeamBike { team: string; year: number; label: string; image: ImageSet; logo: TeamLogo | null }
interface Entry { file: string; label: string; year: number | null }

const DIR = path.join(process.cwd(), "public/img/team-bikes");
let entries: Entry[] | null = null;
function index(): Entry[] {
  if (entries) return entries;
  try { entries = JSON.parse(fs.readFileSync(path.join(DIR, "index.json"), "utf8")) as Entry[]; } catch { entries = []; }
  return entries;
}

/**
 * Code UCI de chaque team (préfixe des fichiers « CODE_Marque_Modèle_Année » du dossier Team bike).
 * Notion ne stocke pas ce code : ajouter ici une ligne pour chaque nouvelle team.
 */
const TEAM_CODES: Record<string, string> = {
  "aon racing": "AON",
  "canyon dh racing": "CDH",
  "commencal schwalbe by les orres": "CLO",
  "commencal muc off by riding addiction": "CMO",
  "continental atherton": "ATH",
  "cube factory racing": "CBG",
  "frameworks racing trp": "FWR",
  "giant factory off road team dh": "GFT",
  "mondraker factory racing dh": "MFR",
  "ms racing": "MSR",
  "norco x adidas race division": "NRD",
  "norco race division": "NRD",
  "nukeproof axess racing": "NAR",
  "orbea fmd racing": "FMD",
  "santa cruz burgtec by goodman": "SBG",
  "santa cruz syndicate": "SCS",
  "scott downhill factory": "SDH",
  "scott dh factory racing": "SDH",
  "specialized gravity": "SGR",
  "trek unbroken dh": "TFD",
  "trek factory racing dh": "TFD",
  "unno factory racing dh": "UFR",
  "yeti fox factory race team": "YET",
};

// Mots trop génériques pour identifier une team (repli quand la team n'a pas de code connu).
const NOISE = new Set(["team", "racing", "factory", "by", "the", "and", "de", "du", "la", "le", "les", "pro", "mtb", "dh", "gravity", "bike", "bikes", "x", "race", "division"]);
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

/** « CLO_Commencal_Supreme_DH_2026 » → code CLO, vélo « Commencal Supreme DH ». */
function parse(label: string): { code: string | null; bike: string } {
  const parts = label.split(/[_;]/).map((x) => x.trim()).filter(Boolean);
  const code = parts[0] && /^[A-Z]{3}$/.test(parts[0]) ? parts[0] : null;
  const bike = (code ? parts.slice(1) : parts)
    .filter((x) => !/^(?:19|20)\d{2}$/.test(x) && !/^reference.to.confirm$/i.test(x))
    .map((x) => x.replace(/-/g, " "))
    .join(" ");
  return { code, bike };
}

const yearOf = (season: string | null | undefined) => Number((season ?? "").match(/(?:19|20)\d{2}/)?.[0]) || null;

/** Image du vélo de la team d'un rider pour une saison, ou null. */
export function teamBikeFor(team: string, year: number): TeamBike | null {
  const sameYear = index().filter((e) => e.year == null || e.year === year);
  const code = TEAM_CODES[normText(team)];
  let hit: Entry | undefined;
  if (code) hit = sameYear.find((e) => parse(e.label).code === code);
  else {
    // Team sans code connu : le nom de la team doit désigner un seul fichier.
    const scored = sameYear.map((e) => ({ e, score: teamScore(team, e.label) })).filter((x) => x.score >= 0.5).sort((a, b) => b.score - a.score);
    if (scored.length === 1 || (scored.length > 1 && scored[0].score > scored[1].score)) hit = scored[0].e;
  }
  if (!hit) return null;
  const image = imageSet(`/img/team-bikes/${hit.file}`, 1200, 800, true);
  return image ? { team, year, label: parse(hit.label).bike, image, logo: teamLogo(team) } : null;
}

/**
 * Vélos de team d'un rider sans équipement lié, de la saison la plus récente à la plus ancienne.
 * Saisons : historique Team ↔ Rider de Notion, sinon la team actuelle sur la saison en cours.
 */
type WithHistory = Rider;

/** Team actuelle : celle de Notion pour la saison en cours, sinon la plus récente de l'historique Team ↔ Rider. */
export function currentTeam(rider: WithHistory): string | null {
  if (rider.team) return rider.team;
  const latest = (rider.team_history ?? [])
    .filter((h) => h.team)
    .sort((a, b) => (yearOf(b.season) ?? 0) - (yearOf(a.season) ?? 0))[0];
  return latest?.team ?? null;
}

export function teamBikes(rider: WithHistory, season: number): TeamBike[] {
  if (rider.equipment.length) return [];
  const team = currentTeam(rider);
  const rows = (rider.team_history ?? [])
    .map((h) => ({ team: h.team ?? "", year: yearOf(h.season) }))
    .filter((h): h is { team: string; year: number } => !!h.team && !!h.year);
  if (!rows.length && team) rows.push({ team, year: season });
  const seen = new Set<string>();
  return rows
    .sort((a, b) => b.year - a.year)
    .map((h) => teamBikeFor(h.team, h.year))
    .filter((b): b is TeamBike => !!b && !seen.has(b.image.src) && !!seen.add(b.image.src));
}
