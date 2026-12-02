"use client";
import { useEffect, useState } from "react";
import type { CompetitionIndex, CompetitionView } from "@/lib/data/competition-view";
import { fetchJson } from "@/lib/use-json";
import { useBodyClass } from "@/lib/body-class";

type Group = "men" | "women" | "teams";

/** Classement détaillé manche par manche (page /standings), balisage d'origine (.standings-table). */
export default function RoundByRound() {
  useBodyClass("standings-page");
  const [comps, setComps] = useState<CompetitionView[] | null>(null);
  const [error, setError] = useState(false);
  const [sel, setSel] = useState(0);
  const [group, setGroup] = useState<Group>("men");
  const [q, setQ] = useState("");

  useEffect(() => {
    let live = true;
    (async () => {
      const idx = await fetchJson<CompetitionIndex>("/data/competitions/index.json");
      const all = await Promise.all((idx?.competitions ?? []).map((c) => fetchJson<CompetitionView>(`/data/competitions/${c.id}.json`)));
      if (live) setComps(all.filter((x): x is CompetitionView => !!x));
    })().catch(() => live && setError(true));
    return () => { live = false; };
  }, []);

  if (error) return <section className="section"><div className="wrap"><p className="data-note">Standings could not be loaded. Please retry.</p></div></section>;
  if (!comps) return <section className="section"><div className="wrap" style={{ minHeight: "50vh" }}><p className="data-note" aria-busy="true">Loading standings…</p></div></section>;
  const c = comps[sel] ?? comps[0];
  if (!c) return <section className="section"><div className="wrap"><p className="data-note">No standings available yet.</p></div></section>;
  const s = c.standings;
  const last = s.rounds[s.rounds.length - 1];
  const needle = q.trim().toLowerCase();
  const people = (group === "teams" ? [] : s[group]).filter((r) => !needle || `${r.name} ${r.team ?? ""} ${r.country}`.toLowerCase().includes(needle));
  const teams = s.teams.filter((t) => !needle || `${t.team} ${t.riders.map((r) => r.name).join(" ")}`.toLowerCase().includes(needle));
  const tabs: [Group, string][] = [["men", "Men"], ["women", "Women"], ["teams", "Teams"]];

  return (
    <>
      <section className="hero standings-hero">
        <div className="wrap hero-inner">
          <div className="label">Season {c.season}{last ? ` · Updated after round ${s.rounds.length} · ${last.event}` : ""}</div>
          <h1>Results by round.</h1>
        </div>
      </section>
      <section className="section standings-section" id="standings">
        <div className="wrap">
          <div className="standings-overview" aria-label="Season overview">
            <div><strong>{s.rounds.length}</strong><span>Rounds completed</span></div>
            <div><strong>{c.overview.ridersScored}</strong><span>Riders scored</span></div>
            <div><strong>{c.overview.leaders.men?.name ?? "—"}</strong><span>Men leader · {c.overview.leaders.men?.points ?? 0} pts</span></div>
            <div><strong>{c.overview.leaders.women?.name ?? "—"}</strong><span>Women leader · {c.overview.leaders.women?.points ?? 0} pts</span></div>
          </div>
          <div className="standings-toolbar">
            <div>
              <span className="toolbar-label">Competition</span>
              <div className="filters standings-comp">
                {comps.length > 1
                  ? comps.map((x, i) => <button key={x.id} className={`filter-btn${i === sel ? " active" : ""}`} onClick={() => setSel(i)}>{x.name}</button>)
                  : <span className="competition-badge">{c.name}</span>}
              </div>
            </div>
            <div>
              <span className="toolbar-label">Category</span>
              <div className="filters" role="tablist" aria-label="Standings category">
                {tabs.map(([id, label]) => <button key={id} className={`filter-btn${group === id ? " active" : ""}`} role="tab" aria-selected={group === id} onClick={() => setGroup(id)}>{label}</button>)}
              </div>
            </div>
            <label className="standings-search"><span>Search</span> <input className="search-input" type="search" placeholder="Rider, team or country…" value={q} onChange={(e) => setQ(e.target.value)} /></label>
          </div>

          <div className="standings-block is-shown">
            <div className="standings-swipe" aria-hidden="true"><span>Swipe to see every round</span><b>→</b></div>
            <div className="standings-scroll">
              {group === "teams" ? (
                <table className="standings-table">
                  <caption>Team standings for {c.name} after {s.rounds.length} rounds</caption>
                  <thead><tr><th scope="col">#</th><th scope="col">Team</th><th scope="col">Riders</th><th scope="col" className="total">Pts</th></tr></thead>
                  <tbody>
                    {teams.map((t) => (
                      <tr key={t.team}>
                        <td className={`pos${t.rank <= 3 ? ` p${t.rank}` : ""}`}>{t.rank}</td>
                        <td className="who">{t.team}<span className="mobile-total">{t.total} pts</span></td>
                        <td className="nat">{t.riders.length}</td><td className="total">{t.total}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <table className="standings-table">
                  <caption>{group === "men" ? "Men" : "Women"} Elite standings for {c.name} after {s.rounds.length} rounds</caption>
                  <thead>
                    <tr>
                      <th scope="col">#</th><th scope="col">Rider</th><th scope="col">Nat</th>
                      {s.rounds.map((r) => <th key={r.slug} scope="col" className="rd" title={r.event}><abbr title={r.event}>{r.abbr}</abbr></th>)}
                      <th scope="col" className="total">Pts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {people.map((p) => (
                      <tr key={p.slug}>
                        <td className={`pos${p.rank <= 3 ? ` p${p.rank}` : ""}`}>{p.rank}</td>
                        <td className="who"><a href={`/riders/${p.slug}`}>{p.name}</a> <span className="sub">{p.team ?? "Privateer"}</span> <span className="mobile-total">{p.total} pts</span></td>
                        <td className="nat">{p.country}</td>
                        {p.cells.map((cell, i) => (
                          <td key={i} className={`rd${cell?.scored ? " scored" : ""}`} title={cell?.place ?? undefined}>{cell ? (cell.pts ?? "·") : "·"}</td>
                        ))}
                        <td className="total">{p.total}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            {((group === "teams" && teams.length === 0) || (group !== "teams" && people.length === 0)) && <p className="standings-empty">No result matches your search.</p>}
          </div>
        </div>
      </section>
    </>
  );
}
