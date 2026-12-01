import "server-only";
import fs from "node:fs";
import path from "node:path";

export type StaticPage = { title: string; description: string; html: string; setup?: import("./rider-view").WinterSetupView };

const DIR = path.join(process.cwd(), "data/notion/static-pages");

/**
 * Pages reprises telles quelles de la prod (build.py), exportées par
 * pipeline/scripts/export_competition_pages.py dans data/notion/static-pages/<nom>.json
 * (les catégories d'équipement dans static-pages/equipment/<slug>.json).
 * null tant qu'aucun export n'existe (dev local sans données Notion).
 */
export function staticPage(name: "brands" | "standings" | "about" | "equipment" | "equipment-winter" | `equipment/${string}` | `winter-riders/${string}`): StaticPage | null {
  try {
    const page = JSON.parse(fs.readFileSync(path.join(DIR, `${name}.json`), "utf8")) as StaticPage;
    return page.html ? page : null;
  } catch { return null; }
}

/** Slugs des catégories d'équipement exportées (frame, fork, rearshock…). */
export function equipmentPageSlugs(): string[] {
  try {
    return fs.readdirSync(path.join(DIR, "equipment")).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)).sort();
  } catch { return []; }
}
