"use client";
import { useState } from "react";
import { useJson } from "@/lib/use-json";
import type { CompetitionIndex } from "@/lib/data/competition-view";
import { L } from "./parts";

export default function Hub() {
  const idx = useJson<CompetitionIndex>("/data/competitions/index.json");
  const [year, setYear] = useState("all");
  const list = idx.status === "ready" ? idx.data.competitions : [];
  // Années d'une saison : comme l'ancien site, toute année écrite dans la saison, le nom ou l'identifiant.
  const yearsOf = (c: (typeof list)[number]) => [...new Set(`${c.season} ${c.name} ${c.id}`.match(/\b20\d{2}\b/g) ?? [String(c.season)])];
  const years = [...new Set(list.flatMap(yearsOf))].sort().reverse();
  const shown = list.filter((c) => year === "all" || yearsOf(c).includes(year));
  const sections = years.filter((y) => year === "all" || y === year)
    .map((y) => ({ year: y, items: shown.filter((c) => yearsOf(c).includes(y)).sort((a, b) => a.shortName.localeCompare(b.shortName)) }))
    .filter((x) => x.items.length);
  return (
    <section className="section competitions-list">
      <div className="wrap">
        <div className="section-head">
          <h1 className="label competition-hub-title">Competitions tracked</h1>
          <span className="see-all">{idx.status === "ready" ? `${list.length} competition ${list.length === 1 ? "series" : "series"} currently tracked here` : " "}</span>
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
            <div className="competition-year-heading"><div><span className="label">Season</span><h2 id={`season-${y}-title`}>{y}</h2></div><div className="competition-year-actions"><span>{items.length} {items.length === 1 ? "competition" : "competitions"}</span></div></div>
            <div className="competition-grid">
              {items.map((c) => (
                <article className={c.logo ? "competition-card has-logo" : "competition-card"} key={c.id}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {c.logo && <div className="competition-card-logo"><img src={c.logo.src} alt={c.logo.name} decoding="async" /></div>}
                  <div className="competition-card-top"><span className="competition-status">Results available</span><span>{c.season}</span></div>
                  <div className="competition-sport">{c.sport} · {c.discipline}</div>
                  <h2>{c.shortName}</h2>
                  <div className="competition-card-stats"><span><strong>{c.rounds}</strong> events</span><span><strong>{c.riders}</strong> riders</span><span><strong>{c.teams}</strong> teams</span></div>
                  <L className="btn btn-solid" href={`/competitions/${c.id}`}>Explore {c.shortName} results</L>
                </article>
              ))}
            </div>
          </section>
        ))}
        {idx.status === "ready" && shown.length === 0 && <p className="competition-year-empty">No competition is currently tracked for this season.</p>}
      </div>
    </section>
  );
}
