"use client";
import { useState } from "react";
import type { CompetitionView } from "@/lib/data/competition-view";
import { Crumbs, SubNav, pad2 } from "./parts";

type Group = "men" | "women" | "teams";

export default function CleanStandings({ c }: { c: CompetitionView }) {
  const [group, setGroup] = useState<Group>("men");
  const [q, setQ] = useState("");
  const s = c.standings;
  const needle = q.trim().toLowerCase();
  const people = (group === "teams" ? [] : s[group]).filter((r) => !needle || `${r.name} ${r.team ?? ""} ${r.country}`.toLowerCase().includes(needle));
  const teams = s.teams.filter((t) => !needle || `${t.team} ${t.riders.map((r) => r.name).join(" ")}`.toLowerCase().includes(needle));
  const menLead = s.men[0], womenLead = s.women[0];
  const tabs: [Group, string][] = [["men", "Men"], ["women", "Women"], ["teams", "Teams"]];

  const podium = (group === "teams" ? s.teams : s[group]).slice(0, 3);
  return (
    <>
      <section className="competition-standings-hero">
        <div className="wrap">
          <div className="label">{c.sport} · {c.discipline} · {c.season}</div>
          <h1>{c.season} UCI Downhill standings.</h1>
          <p>{c.name} — the current championship order for Elite Men, Elite Women and teams.</p>
          <div className="standings-hero-meta">
            <span><strong>{s.rounds.length}</strong> rounds</span>
            <span><strong>{c.overview.ridersScored}</strong> riders scored</span>
            <span><strong>{menLead?.name} · {womenLead?.name}</strong> category leaders</span>
          </div>
        </div>
      </section>
      <SubNav c={c} tab="standings" />
      <Crumbs c={c} last="Standings" />
      <section className="section clean-standings-section">
        <div className="wrap">
          <div className="clean-standings-heading">
            <div><div className="label">Championship order</div><h2>Current ranking.</h2></div>
            <a className="see-all" href="/standings">Round-by-round detail →</a>
          </div>
          <div className="standings-toolbar clean-standings-toolbar">
            <div>
              <span className="toolbar-label">Category</span>
              <div className="filters" role="tablist" aria-label="Standings category">
                {tabs.map(([id, label]) => <button key={id} className={`filter-btn${group === id ? " active" : ""}`} role="tab" aria-selected={group === id} onClick={() => setGroup(id)}>{label}</button>)}
              </div>
            </div>
            <label className="standings-search"><span>Search</span><input className="search-input" type="search" placeholder="Rider, team or country…" value={q} onChange={(e) => setQ(e.target.value)} /></label>
          </div>

          <section className="standings-block clean-standings-panel is-shown">
            <div className="clean-podium">
              {group === "teams"
                ? s.teams.slice(0, 3).map((t, i) => (
                    <div key={t.team} className={`clean-podium-card podium-${i + 1}`}><span className="clean-podium-rank">{pad2(t.rank)}</span><div><strong>{t.team}</strong><small>{t.riders.length} tracked riders</small></div><b>{t.total}<small>pts</small></b></div>
                  ))
                : (podium as typeof s.men).map((p, i) => (
                    <a key={p.slug} className={`clean-podium-card podium-${i + 1}`} href={`/riders/${p.slug}`}><span className="clean-podium-rank">{pad2(p.rank)}</span><div><strong>{p.name}</strong><small>{p.team ?? "Privateer"} · {p.country}</small></div><b>{p.total}<small>pts</small></b></a>
                  ))}
            </div>
            <div className="standings-scroll clean-standing-list">
              {group === "teams" ? (
                <>
                  <div className="clean-standing-head"><span>Rank</span><span>Team</span><span>Riders</span><span>Nation</span><span>Points</span></div>
                  {teams.map((t) => (
                    <div className="clean-standing-row team-standing-row" key={t.team}>
                      <span className="clean-standing-rank">{pad2(t.rank)}</span>
                      <span className="clean-standing-name"><strong>{t.team}</strong><small>{t.riders.map((r) => r.name).join(", ")}</small></span>
                      <span className="clean-standing-team">{t.riders.length} riders</span><span className="clean-standing-nation">—</span><b>{t.total}<small>pts</small></b>
                    </div>
                  ))}
                </>
              ) : (
                <>
                  <div className="clean-standing-head"><span>Rank</span><span>Rider</span><span>Team</span><span>Nation</span><span>Points</span></div>
                  {people.map((p) => (
                    <a className="clean-standing-row" href={`/riders/${p.slug}`} key={p.slug}>
                      <span className="clean-standing-rank">{pad2(p.rank)}</span>
                      <span className="clean-standing-name"><strong>{p.name}</strong><small>{p.team ?? "Privateer"} · {p.country}</small></span>
                      <span className="clean-standing-team">{p.team ?? "Privateer"}</span><span className="clean-standing-nation">{p.country}</span><b>{p.total}<small>pts</small></b>
                    </a>
                  ))}
                </>
              )}
            </div>
            {((group === "teams" && teams.length === 0) || (group !== "teams" && people.length === 0)) && <p className="standings-empty">No {group === "teams" ? "team" : "rider"} matches your search.</p>}
          </section>

          <div className="clean-standings-note"><strong>How to read this ranking</strong><p>Points are attached to this competition only. The detailed view keeps every recorded round visible, while this page focuses on the championship order.</p><a href="/methodology">Read the methodology →</a></div>
        </div>
      </section>
    </>
  );
}
