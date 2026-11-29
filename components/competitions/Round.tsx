"use client";
import { useState } from "react";
import type { CompetitionView, RoundResultRow } from "@/lib/data/competition-view";
import { Crumbs, SubNav, pad2 } from "./parts";

type Stage = "Qualifier" | "Final";

function Table({ caption, rows }: { caption: string; rows: RoundResultRow[] }) {
  const showTime = rows.some((r) => r.time);
  const showPoints = rows.some((r) => r.points != null);
  return (
    <div className="round-table-scroll standings-scroll" tabIndex={0} role="region" aria-label={`${caption}, horizontally scrollable`}>
      <table className="round-results">
        <caption>{caption}</caption>
        <thead><tr><th scope="col">Result</th><th scope="col">Rider</th><th scope="col">Nation</th>{showTime && <th scope="col">Time</th>}{showPoints && <th scope="col">Points</th>}</tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.slug}>
              <td className="round-place">{row.result}</td>
              <th scope="row"><a href={`/riders/${row.slug}`}>{row.name}</a><small>{row.team ?? "Privateer"}</small></th>
              <td>{row.nation}</td>
              {showTime && <td className="round-time">{row.time ?? "—"}</td>}
              {showPoints && <td className="round-points">{row.points ?? "—"}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Round({ c, slug }: { c: CompetitionView; slug: string }) {
  const r = c.rounds.find((x) => x.slug === slug);
  const res = r && c.results[r.slug];
  const [picked, setPicked] = useState<Stage | null>(null);
  if (!r || !res) return <div className="section"><div className="wrap"><h1>Round not found</h1></div></div>;

  const stage: Stage = picked && res.stages.includes(picked) ? picked : res.stages.includes("Final") ? "Final" : res.stages[0];
  const view = res.byStage[stage]!;
  const label = r.event;
  return (
    <>
      <section className="round-hero">
        <div className="wrap">
          <div className="label">Round {pad2(r.index + 1)} · {c.discipline} · {c.season}</div>
          <h1>{label}</h1>
          <p>Recorded Elite Men and Elite Women results for {c.name}, connected to each rider profile and season points.</p>
          <div className="round-hero-stats"><span><strong>{res.counts.men + res.counts.women}</strong> results</span><span><strong>{res.counts.men}</strong> men</span><span><strong>{res.counts.women}</strong> women</span></div>
        </div>
      </section>
      <SubNav c={c} tab="rounds" />
      <Crumbs c={c} last={label} />
      <section className="section round-summary">
        <div className="wrap">
          <div className="round-summary-grid">
            <div>
              <div className="label">Round overview</div>
              <h2>Race snapshot.</h2>
              <p>This page reflects the results currently recorded in the RidersFanatics dataset. A missing rider means no result is yet attached to this round in our source data; it does not automatically imply a DNS or absence.</p>
            </div>
            <div className="round-winners">
              {r.winners.men && <a href={`/riders/${r.winners.men.slug}`}><span>Men winner</span><strong>{r.winners.men.name}</strong><small>{r.winners.men.result}</small></a>}
              {r.winners.women && <a href={`/riders/${r.winners.women.slug}`}><span>Women winner</span><strong>{r.winners.women.name}</strong><small>{r.winners.women.result}</small></a>}
            </div>
          </div>
        </div>
      </section>
      <section className="section round-results-section">
        <div className="wrap">
          {res.stages.length > 1 && (
            <div className="standings-toolbar">
              <div>
                <span className="toolbar-label">Session</span>
                <div className="filters" role="tablist" aria-label="Race session">
                  {res.stages.map((st) => <button key={st} className={`filter-btn${st === stage ? " active" : ""}`} role="tab" aria-selected={st === stage} onClick={() => setPicked(st)}>{st}</button>)}
                </div>
              </div>
            </div>
          )}
          {(["men", "women"] as const).map((g) => {
            const name = g === "men" ? "Men" : "Women";
            return (
              <section className="round-category" key={g}>
                <div className="round-category-head">
                  <div><div className="label">{name} Elite</div><h2>{name} results</h2></div>
                  <span>{view[g].length} tracked riders</span>
                </div>
                {view[g].length > 0
                  ? <Table caption={`${res.stages.length > 1 ? `${stage} ` : ""}${name} results for ${label}`} rows={view[g]} />
                  : <p className="standings-empty">No {stage.toLowerCase()} {name.toLowerCase()} results are recorded for this event.</p>}
              </section>
            );
          })}
          {view.teams.length > 0 && (
            <section className="round-category">
              <div className="round-category-head"><div><div className="label">Teams</div><h2>Team results</h2></div><span>{view.teams.length} teams</span></div>
              <div className="round-table-scroll standings-scroll" tabIndex={0} role="region" aria-label="Team results, horizontally scrollable">
                <table className="round-results">
                  <caption>{res.stages.length > 1 ? `${stage} ` : ""}team results for {label}</caption>
                  <thead><tr><th scope="col">Rank</th><th scope="col">Team</th><th scope="col">Riders</th>{view.teams.some((t) => t.points != null) && <th scope="col">Points</th>}</tr></thead>
                  <tbody>
                    {view.teams.map((t) => (
                      <tr key={t.team}>
                        <td className="round-place">{pad2(t.rank)}</td>
                        <th scope="row">{t.team}<small>{t.riders.join(", ")}</small></th>
                        <td>{t.count} riders</td>
                        {view.teams.some((x) => x.points != null) && <td className="round-points">{t.points ?? "—"}</td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      </section>
    </>
  );
}
