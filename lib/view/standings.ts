import "server-only";
import { getRounds, getStandings, getTeamStandings, riderTotal, type Competition } from "@/lib/domain/competitions";

export interface StandingsView {
  id: string; name: string; season: number;
  rounds: { slug: string; name: string; event: string; abbr: string; month: string }[];
  men: PersonRow[]; women: PersonRow[]; teams: TeamView[];
}
/** Cellule d'une manche : points (null = pas de résultat), place affichée en infobulle. */
export interface Cell { pts: number | null; place: string | null; scored: boolean }
export interface PersonRow { rank: number; slug: string; name: string; team: string | null; country: string; total: number; cells: (Cell | null)[] }
export interface TeamView { rank: number; team: string; total: number; riders: { slug: string; name: string }[] }

/** 'South Korea (May)' -> 'KOR MAY' (short_event de build.py) : le mois distingue deux étapes dans un même pays. */
export function shortEvent(ev: string): string {
  const m = ev.match(/^(.*?)\s*\(([^)]*)\)\s*$/);
  const place = (m ? m[1] : ev).trim(), month = m ? m[2] : "";
  const country = place.includes(",") ? place.split(",").pop()!.trim() : place;
  const codes: Record<string, string> = { "South Korea": "KOR", France: "FRA", Austria: "AUT", Switzerland: "SUI", Italy: "ITA", Andorra: "AND" };
  const words = country.split(/\s+/).filter(Boolean);
  const fallback = (words.length ? words[words.length - 1] : ev).slice(0, 3).toUpperCase();
  return `${codes[country] ?? fallback} ${month.slice(0, 3).toUpperCase()}`.trim();
}

export function standingsView(c: Competition): StandingsView {
  const rounds = getRounds(c);
  const rows = (g: "men" | "women"): PersonRow[] =>
    getStandings(c, g).map((s) => ({
      rank: s.rank, slug: s.rider.slug, name: s.rider.display_name, team: s.rider.team,
      country: s.rider.country_code ?? s.rider.country ?? "", total: s.total,
      cells: rounds.map((r) => {
        const h = s.byEvent[r.event];
        if (!h) return null;
        return { pts: h.points ?? null, place: h.result ?? null, scored: (h.points ?? 0) > 0 };
      }),
    }));
  return {
    id: c.id, name: c.name, season: c.season,
    rounds: rounds.map((r) => ({ slug: r.slug, name: r.name, event: r.event, abbr: shortEvent(r.event), month: r.month })),
    men: rows("men"), women: rows("women"),
    teams: getTeamStandings(c).map((t) => ({
      rank: t.rank, team: t.team, total: t.total,
      riders: t.riders.map((r) => ({ slug: r.slug, name: r.display_name })),
    })),
  };
}
export { riderTotal };
