import "server-only";
import fs from "node:fs";
import path from "node:path";

export type StaticPage = { title: string; description: string; html: string };

/**
 * Pages reprises telles quelles de la prod (build.py), exportées par
 * pipeline/scripts/export_competition_pages.py dans data/notion/static-pages/<nom>.json.
 * null tant qu'aucun export n'existe (dev local sans données Notion).
 */
export function staticPage(name: "brands" | "standings" | "about"): StaticPage | null {
  try {
    const page = JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/notion/static-pages", `${name}.json`), "utf8")) as StaticPage;
    return page.html ? page : null;
  } catch { return null; }
}
