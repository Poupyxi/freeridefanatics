import "server-only";
import fs from "node:fs";
import path from "node:path";
import { getRiders } from "@/lib/data/riders";
import type { HistoryRow, Rider } from "@/lib/data/types";
import { IS_PREPROD } from "@/lib/site";
import { genderOf, type Gender } from "./ladders";
import { slugify } from "./text";
import { compareRound, historyPlace, resultStatus, roundSortKey } from "./results";

export interface Competition {
  id: string;
  name: string;
  shortName: string;
  sport: string;
  discipline: string;
  season: number;
  status: string;
  /** Logo de la saison (Drive, sinon logo embarqué du pipeline), servi depuis /img/competitions. */
  logo?: { src: string; name: string };
}
export interface RoundInfo { event: string; slug: string; name: string; place: string; month: string; index: number }

interface RawSeries { id: string; name: string; short_name?: string; sport?: string; discipline?: string; season?: number; status?: string }

function loadSeries(): RawSeries[] {
  const notion = path.join(process.cwd(), "data/notion/competitions.json");
  const file = process.env.RF_COMPETITIONS_PATH
    ? path.resolve(process.env.RF_COMPETITIONS_PATH)
    : fs.existsSync(notion) ? notion : path.join(process.cwd(), "data/competitions.json");
  return (JSON.parse(fs.readFileSync(file, "utf8")).series ?? []) as RawSeries[];
}

/** Logos résolus par pipeline/scripts/export_competition_logos.py (même règle que l'ancien site). */
function loadLogos(): Record<string, { src: string; name: string }> {
  const file = path.join(process.cwd(), "data/notion/competition-logos.json");
  if (!fs.existsSync(file)) return {};
  const logos = JSON.parse(fs.readFileSync(file, "utf8")) as Record<string, { src: string; name: string }>;
  return Object.fromEntries(Object.entries(logos).filter(([, l]) => fs.existsSync(path.join(process.cwd(), "public", l.src))));
}

export function getCompetitions(): Competition[] {
  const logos = loadLogos();
  return loadSeries()
    .filter((s) => IS_PREPROD || s.status === "published")
    .map((s) => ({
      id: s.id, name: s.name, shortName: s.short_name ?? s.name, sport: s.sport ?? "Mountain bike",
      discipline: s.discipline ?? "Downhill", season: s.season ?? new Date().getFullYear(), status: s.status ?? "draft",
      logo: logos[s.id],
    }));
}
export const getCompetition = (id: string) => getCompetitions().find((c) => c.id === id);

/** Slugs publics stables des manches UCI 2026 (UCI_2026_ROUND_SLUGS dans build.py). */
const UCI_ROUNDS: Record<string, { slug: string; name: string }> = {
  "mona-yongpyong-south-korea-may": { slug: "mona-yongpyong", name: "Mona Yongpyong" },
  "loudenvielle-france-may": { slug: "loudenvielle", name: "Loudenvielle" },
  "leogang-austria-june": { slug: "leogang", name: "Leogang" },
  "switzerland-june": { slug: "lenzerheide", name: "Lenzerheide" },
  "la-thuile-italy-july": { slug: "la-thuile", name: "La Thuile" },
  "andorra-july": { slug: "pal-arinsal", name: "Pal Arinsal" },
};

const inComp = (h: HistoryRow, c: Competition) => h.category === c.name;

/** Ordre des manches : fusion topologique des historiques de chaque rider (premier vu gagne). */
export function getRounds(c: Competition): RoundInfo[] {
  const order: string[] = [];
  const after = new Map<string, Set<string>>();
  for (const r of getRiders()) {
    const evs = r.competition_history.filter((h) => inComp(h, c)).map((h) => h.event);
    for (const e of evs) if (!after.has(e)) { after.set(e, new Set()); order.push(e); }
    for (let i = 0; i < evs.length - 1; i++) after.get(evs[i])!.add(evs[i + 1]);
  }
  const indeg = new Map(order.map((e) => [e, 0]));
  for (const s of after.values()) for (const e of s) indeg.set(e, (indeg.get(e) ?? 0) + 1);
  const out: string[] = [];
  const pending = [...order];
  while (pending.length) {
    let i = pending.findIndex((e) => (indeg.get(e) ?? 0) === 0);
    if (i < 0) i = 0; // cycle : repli sur l'ordre de première apparition
    const [e] = pending.splice(i, 1);
    out.push(e);
    for (const n of after.get(e) ?? []) indeg.set(n, (indeg.get(n) ?? 1) - 1);
  }
  return out.map((event, index) => {
    // Mêmes URL que la prod (competition_round_path_slug) : seule la Coupe du monde UCI 2026 retire l'année du titre Notion.
    const uci = c.id === "uci-mtb-world-cup-dh-2026";
    const key = uci ? slugify(event).replace(/-20\d{2}$/, "") : slugify(event);
    const known = uci ? UCI_ROUNDS[key] : undefined;
    const month = event.match(/\(([^)]+)\)/)?.[1] ?? "";
    const place = event.replace(/\s*\([^)]*\)/, "").split(",").slice(1).join(",").trim() || event.replace(/\s*\([^)]*\)/, "");
    return {
      event, index, month,
      slug: known?.slug ?? key,
      name: known?.name ?? event.replace(/\s*\([^)]*\)/, "").split(",")[0].trim(),
      place,
    };
  });
}

export interface StandingRow {
  rank: number; rider: Rider; total: number; places: number[];
  byEvent: Record<string, HistoryRow | undefined>;
}

const sortedPlaces = (rows: HistoryRow[]) => rows.filter((h) => h.place).map((h) => h.place!).sort((a, b) => a - b);

function cmpCountback(a: number[], b: number[]) {
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    const x = a[i] ?? Infinity, y = b[i] ?? Infinity;
    if (x !== y) return x - y;
  }
  return 0;
}

/** Classement : points desc, countback des places, derniers points, nom (competition_rank_key). */
export function getStandings(c: Competition, gender: Gender): StandingRow[] {
  const rounds = getRounds(c);
  const rows = getRiders()
    .filter((r) => genderOf(r.gender_category) === gender)
    .map((rider) => {
      const hist = rider.competition_history.filter((h) => inComp(h, c));
      const byEvent: StandingRow["byEvent"] = {};
      for (const h of hist) byEvent[h.event] = h;
      const total = hist.reduce((s, h) => s + (h.points ?? 0), 0);
      const lastEv = [...rounds].reverse().find((r) => (byEvent[r.event]?.points ?? 0) > 0);
      return { rider, hist, byEvent, total, places: sortedPlaces(hist), last: lastEv ? byEvent[lastEv.event]!.points! : 0 };
    })
    .filter((r) => r.total > 0 || r.hist.length > 0);
  rows.sort((a, b) => b.total - a.total || cmpCountback(a.places, b.places) || b.last - a.last || a.rider.display_name.localeCompare(b.rider.display_name));
  return rows.map((r, i) => ({ rank: i + 1, rider: r.rider, total: r.total, places: r.places, byEvent: r.byEvent }));
}

export interface TeamRow { rank: number; team: string; total: number; riders: Rider[] }

export function getTeamStandings(c: Competition): TeamRow[] {
  const map = new Map<string, { total: number; riders: Rider[] }>();
  for (const r of getRiders()) {
    if (!r.team || /privateer/i.test(r.team)) continue;
    const pts = r.competition_history.filter((h) => inComp(h, c)).reduce((s, h) => s + (h.points ?? 0), 0);
    if (!r.competition_history.some((h) => inComp(h, c))) continue;
    const e = map.get(r.team) ?? { total: 0, riders: [] };
    e.total += pts; e.riders.push(r); map.set(r.team, e);
  }
  return [...map.entries()]
    .sort((a, b) => b[1].total - a[1].total || a[0].localeCompare(b[0]))
    .map(([team, v], i) => ({ rank: i + 1, team, total: v.total, riders: v.riders.sort((x, y) => riderTotal(y, c) - riderTotal(x, c)) }));
}

export const riderTotal = (r: Rider, c: Competition) =>
  r.competition_history.filter((h) => inComp(h, c)).reduce((s, h) => s + (h.points ?? 0), 0);

export interface RoundResult { rider: Rider; row: HistoryRow }
export function getRoundResults(c: Competition, round: RoundInfo, gender: Gender): RoundResult[] {
  const out: RoundResult[] = [];
  for (const rider of getRiders()) {
    if (genderOf(rider.gender_category) !== gender) continue;
    const row = rider.competition_history.find((h) => inComp(h, c) && h.event === round.event);
    if (row) out.push({ rider, row });
  }
  const key = (x: RoundResult) => roundSortKey(historyPlace(x.row, genderOf(x.rider.gender_category)), resultStatus(x.row), x.row.points, x.rider.display_name);
  return out.sort((a, b) => compareRound(key(a), key(b)));
}
