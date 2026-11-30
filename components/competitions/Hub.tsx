"use client";
import { useState } from "react";
import { useJson } from "@/lib/use-json";
import type { CompetitionIndex } from "@/lib/data/competition-view";
import { L } from "./parts";

export default function Hub() {
  const idx = useJson<CompetitionIndex>("/data/competitions/index.json");
  const [year, setYear] = useState("all");
  const list = idx.status === "ready" ? idx.data.competitions : [];
  const years = [...new Set(list.map((c) => String(c.season)))].sort();
  const shown = list.filter((c) => year === "all" || String(c.season) === year);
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
        <div className="competition-grid">
          {shown.map((c) => (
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
        {idx.status === "ready" && shown.length === 0 && <p className="competition-year-empty">No competition is currently tracked for this season.</p>}
      </div>
    </section>
  );
}
