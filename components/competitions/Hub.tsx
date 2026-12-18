"use client";
import { useEffect, useRef } from "react";
import "@/app/legacy/ranking-share.css";
import { mountRankingShare } from "@/lib/ranking-share";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useJson } from "@/lib/use-json";
import type { CompetitionIndex } from "@/lib/data/competition-view";
import { L } from "./parts";
import { useSeason } from "@/components/SeasonSwitch";

type Row = CompetitionIndex["competitions"][number];
const name = (c: Row) => c.card?.displayName || c.shortName;
/** Compteurs de la carte : ceux de build.py, sinon les nôtres sans les zéros (équipes à partir de 5). */
const stats = (c: Row): [number, string][] => c.card?.stats ?? ([[c.rounds, "event", "events"], [c.riders, "rider", "riders"], [c.teams, "team", "teams"]] as const)
  .filter(([v, one]) => v > 0 && (one !== "team" || v >= 5)).map(([v, one, many]) => [v, v === 1 ? one : many]);
/** Ordre de la prod : dernière course la plus récente d'abord, compétitions sans date à la fin. */
const byProdOrder = (a: Row, b: Row) => {
  const da = a.card?.latestRaceDate ?? "", db = b.card?.latestRaceDate ?? "";
  if (!da !== !db) return da ? -1 : 1;
  return db.localeCompare(da) || name(a).localeCompare(name(b));
};

export default function Hub() {
  const idx = useJson<CompetitionIndex>("/data/competitions/index.json");
  const season = useSeason();
  // Fond bleu très léger en hiver sur toute la page (classe retirée en quittant le hub).
  useEffect(() => {
    document.body.classList.add("competitions-hub-page");
    return () => document.body.classList.remove("competitions-hub-page");
  }, []);
  // L'année choisie vit dans l'URL (?year=2027) : le menu du header y mène directement.
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const setYear = (y: string) => router.replace(y === "all" ? pathname : `${pathname}?year=${y}`, { scroll: false });
  const all = idx.status === "ready" ? idx.data.competitions : [];
  // Été (vélo) / hiver (ski, snowboard) : même règle que competition_is_winter dans build.py.
  const isWinter = (c: (typeof all)[number]) => `${c.sport} ${c.discipline} ${c.name}`.toLowerCase().replace(/-/g, " ").split(/\s+/).some((w) => w === "ski" || w === "snowboard");
  const list = all.filter((c) => isWinter(c) === (season === "winter"));

  // Années d'une saison : comme l'ancien site, toute année écrite dans la saison, le nom ou l'identifiant.
  const yearsOf = (c: (typeof list)[number]) => [...new Set(`${c.season} ${c.name} ${c.id}`.match(/\b20\d{2}\b/g) ?? [String(c.season)])];
  const years = [...new Set(list.flatMap(yearsOf))].sort().reverse();
  // Une année absente de la saison affichée (bascule été/hiver) revient à « All years ».
  const wanted = sp.get("year") ?? "all";
  const year = years.includes(wanted) ? wanted : "all";
  const shown = list.filter((c) => year === "all" || yearsOf(c).includes(year));
  const sections = years.filter((y) => year === "all" || y === year)
    .map((y) => ({ year: y, items: shown.filter((c) => yearsOf(c).includes(y)).sort(byProdOrder) }))
    .filter((x) => x.items.length);
  // « Share season » / « Share calendar » d'une année entière (préprod : données présentes seulement là).
  const yearShare = idx.status === "ready" ? idx.data.yearShare?.[season === "winter" ? "winter" : "summer"] : undefined;
  const sharedYears = sections.filter((x) => yearShare?.[x.year]).map((x) => x.year).join(",");
  const root = useRef<HTMLElement>(null);
  // La saison fait partie de la clé : en passant de l'été à l'hiver avec les mêmes années, les boutons sont remontés.
  useEffect(() => (root.current && sharedYears ? mountRankingShare(root.current) : undefined), [sharedYears, season]);
  return (
    <section className="section competitions-list" ref={root}>
      <div className="wrap">
        {/* Mêmes textes que la prod (build_competitions_hub). */}
        <div className="section-head">
          <div>
            <span className="label">All competitions</span>
            <h1 className="competition-hub-title">Choose a season.</h1>
            <p className="competition-hub-summary">Browse only competitions and seasons currently recorded in the RidersFanatics database.</p>
          </div>
          <span className="see-all">{idx.status === "ready" ? `${list.length} competition series currently tracked here` : "\u00a0"}</span>
        </div>
        <div className="competition-year-filter">
          <label htmlFor="competition-year-select">Year</label>
          <select id="competition-year-select" value={year} onChange={(e) => setYear(e.target.value)}>
            <option value="all">All years</option>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
          <span aria-live="polite">{shown.length} {shown.length === 1 ? "competition" : "competitions"}</span>
        </div>
        {idx.status === "loading" && <p className="data-note" aria-busy="true">Loading competitions…</p>}
        {idx.status === "error" && <p className="data-note">Competitions could not be loaded. Please retry.</p>}
        {sections.map(({ year: y, items }) => (
          <section className="competition-year-section" id={`season-${y}`} aria-labelledby={`season-${y}-title`} key={y}>
            <div className="competition-year-heading"><div><span className="label">Season</span><h2 id={`season-${y}-title`}>{y}</h2></div><div className="competition-year-actions"><span>{items.length} {items.length === 1 ? "competition" : "competitions"}</span>{yearShare?.[y] ? <span data-year-share-payload={JSON.stringify(yearShare[y])} /> : null}</div></div>
            <div className="competition-grid">
              {items.map((c) => (
                <article className={c.logo ? "competition-card has-logo" : "competition-card"} key={c.id}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {c.logo && <div className="competition-card-logo"><img src={c.logo.src} alt={c.logo.name} decoding="async" /></div>}
                  {/* Statut réel d'après les dates des courses (Coming soon · date, Season in progress, Ended), comme la prod. */}
                  <div className="competition-card-top">
                    {c.card ? <span className={`competition-status competition-status-${c.card.statusClass}`}>{c.card.status}</span> : <span className="competition-status" />}
                    <span>{c.season}</span>
                  </div>
                  <div className="competition-sport">{c.sport} · {c.discipline}</div>
                  <h2>{name(c)}</h2>
                  {stats(c).length > 0 && <div className="competition-card-stats">{stats(c).map(([v, label]) => <span key={label}><strong>{v}</strong> {label}</span>)}</div>}
                  <L className="btn btn-solid" href={`/competitions/${c.id}`}>Explore {name(c)} results</L>
                </article>
              ))}
            </div>
          </section>
        ))}
        {idx.status === "ready" && shown.length === 0 && <p className="competition-year-empty">{season === "winter" ? "No winter competition is currently tracked." : "No competition is currently tracked for this season."}</p>}
      </div>
    </section>
  );
}
