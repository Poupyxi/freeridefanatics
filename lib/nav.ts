import "server-only";
import { getCompetitions } from "@/lib/domain/competitions";

/** Une année du menu Competitions, avec le nombre de compétitions d'été (vélo) et d'hiver (ski, snowboard). */
export interface NavYear { year: string; summer: number; winter: number }

/** Été (vélo) / hiver (ski, snowboard) : même règle que competition_is_winter dans build.py. */
const isWinter = (c: { sport: string; discipline: string; name: string }) =>
  `${c.sport} ${c.discipline} ${c.name}`.toLowerCase().replace(/-/g, " ").split(/\s+/).some((w) => w === "ski" || w === "snowboard");

/** Menu Competitions : uniquement les saisons, la plus récente d'abord (filtrées été/hiver dans le header). */
export function competitionMenu(): NavYear[] {
  const byYear = new Map<number, NavYear>();
  for (const c of getCompetitions()) {
    const y = byYear.get(c.season) ?? { year: String(c.season), summer: 0, winter: 0 };
    if (isWinter(c)) y.winter++; else y.summer++;
    byYear.set(c.season, y);
  }
  return [...byYear.entries()].sort((a, b) => b[0] - a[0]).map(([, y]) => y);
}
