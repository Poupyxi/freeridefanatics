import "server-only";
import fs from "node:fs";
import path from "node:path";
import type { Rider } from "./types";
import { imageSet } from "@/lib/images";
import { slugify } from "@/lib/domain/text";
import { hasDiscipline, type Discipline } from "@/lib/domain/disciplines";

/** Lit le snapshot Notion s'il existe, sinon le fichier legacy (dev local). */
function resolveRidersPath(): string {
  const env = process.env.RF_DATA_PATH;
  if (env) return path.resolve(env);
  const notion = path.join(process.cwd(), "data/notion/riders.json");
  return fs.existsSync(notion) ? notion : path.join(process.cwd(), "data/riders.json");
}

let cache: Rider[] | null = null;

const titleCase = (name: string) =>
  name.split(/(\s+)/).map((w) => (w === w.toUpperCase() && /[A-Z]{2,}/.test(w) ? w[0] + w.slice(1).toLowerCase() : w)).join("");

function loadRoutes(): Record<string, string> {
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/rider-routes.json"), "utf8")); } catch { return {}; }
}

/** Tous les riders, toutes disciplines confondues. */
export function getAllRiders(): Rider[] {
  if (cache) return cache;
  const raw = JSON.parse(fs.readFileSync(resolveRidersPath(), "utf8")) as Rider[];
  const routes = loadRoutes();
  const seen = new Set<string>();
  cache = raw.map((r) => {
    // Le snapshot Notion n'a pas toujours de slug : handle Instagram -> routes, sinon nom.
    const handle = (r.instagram ?? "").replace(/^@/, "");
    let slug = r.slug || routes[handle] || slugify(r.display_name ?? r.name);
    if (seen.has(slug)) slug = `${slug}-${slugify(handle || String(seen.size))}`;
    seen.add(slug);
    return {
      ...r,
      slug,
      display_name: r.display_name ?? titleCase(r.name),
      gender_category: r.gender_category ?? "Men Elite",
      equipment: r.equipment ?? [],
      competition_history: r.competition_history ?? [],
      photo: imageSet(`/img/riders/${slug}.webp`, 400, 400, true) ?? undefined,
    };
  });
  return cache;
}

export const getRidersByDiscipline = (d: Discipline): Rider[] => getAllRiders().filter((r) => hasDiscipline(r, d));

/** Riders VTT (la seule discipline publiée pour l'instant) : c'est ce que montrent le site, les classements et le matériel. */
export const getRiders = (): Rider[] => getRidersByDiscipline("bike");

export function getRider(slug: string): Rider | undefined {
  return getRiders().find((r) => r.slug === slug);
}

export function totalPoints(r: Rider, category?: string): number {
  return r.competition_history
    .filter((h) => !category || h.category === category)
    .reduce((s, h) => s + (h.points ?? 0), 0);
}
