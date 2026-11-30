import "server-only";
import { getCompetitions } from "@/lib/domain/competitions";

export interface NavItem { href: string; name: string; sub: string; winter: boolean }
export interface NavGroup { title: string; href: string; items: NavItem[] }

/** Été (vélo) / hiver (ski, snowboard) : même règle que competition_is_winter dans build.py. */
const isWinter = (c: { sport: string; discipline: string; name: string }) =>
  `${c.sport} ${c.discipline} ${c.name}`.toLowerCase().replace(/-/g, " ").split(/\s+/).some((w) => w === "ski" || w === "snowboard");

/** Menu Competitions : compétitions Notion regroupées par saison, la plus récente d'abord (filtrées été/hiver dans le header). */
export function competitionMenu(): NavGroup[] {
  const bySeason = new Map<number, NavItem[]>();
  for (const c of getCompetitions()) {
    const items = bySeason.get(c.season) ?? [];
    items.push({ href: `/competitions/${c.id}`, name: c.shortName, sub: c.discipline, winter: isWinter(c) });
    bySeason.set(c.season, items);
  }
  return [...bySeason.entries()]
    .sort((a, b) => b[0] - a[0])
    .map(([season, items]) => ({ title: String(season), href: "/competitions", items: items.sort((a, b) => a.name.localeCompare(b.name)) }));
}
