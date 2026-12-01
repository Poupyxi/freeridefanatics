"use client";
import { useState } from "react";
import { spaClick, warm } from "@/lib/spa-nav";
import type { RiderView, WinterGearView, WinterSetupView } from "@/lib/data/rider-view";
import s from "./WinterRider.module.css";

/* eslint-disable @next/next/no-img-element -- photos du Drive copiées telles quelles (pas de variantes Next). */

const usage = (g: WinterGearView) => (g.users > 0 ? `Used by ${g.users} of ${g.total} riders` : null);

/** Ski ou snowboard sans photo : silhouette dessinée avec la marque et le modèle. */
function DrawnBoard({ g, side }: { g: WinterGearView; side: "front" | "back" }) {
  return (
    <div className={`${s.drawn} ${side === "back" ? s.drawnBack : ""}`} aria-hidden="true">
      {side === "front" ? (<><span className={s.drawnModel}>{g.model || g.title}</span><span className={s.drawnBar} /><span className={s.drawnBrand}>{g.brand}</span></>)
        : <span className={s.drawnBrand}>Base</span>}
    </div>
  );
}

/** Haut de page « vitrine » : identité du rider à gauche, la paire (ou la planche) debout à droite. */
function Showcase({ r, w }: { r: RiderView; w: WinterSetupView }) {
  const p = w.primary;
  const both = !!(p?.front && p?.back);
  const [view, setView] = useState<"pair" | "front" | "back">("pair");
  const sides: ("front" | "back")[] = !p ? [] : both ? (view === "pair" ? ["front", "back"] : [view]) : ["front"];
  const sportLabel = w.sport === "snowboard" ? "Freeride snowboard" : "Freeride ski";
  const documented = (p ? 1 : 0) + w.gear.length;
  const [first, ...rest] = w.h1.split(" – ");

  return (
    <section className={s.hero} id="rider-profile">
      <div className={s.mountains} aria-hidden="true"><span /><span /><span /></div>
      <div className={`wrap ${s.heroInner}`}>
        <div className={s.identity}>
          <div className={s.kicker}>
            <span className={s.portrait}>{r.photo ? <img src={r.photo.src} alt={r.name} width={84} height={84} /> : <span>{r.initials}</span>}</span>
            <span>{sportLabel} · {r.gender === "women" ? "Women" : "Men"} · Season {r.season}</span>
          </div>
          <h1 className={s.name}>{first}{rest.length > 0 && <small>{rest.join(" – ")}</small>}</h1>
          <p className={s.subtitle}>{w.subtitle}</p>
          <dl className={s.meta}>
            {r.country && <div><dt>Country</dt><dd>{r.country}</dd></div>}
            {r.hometown && <div><dt>Hometown</dt><dd>{r.hometown}</dd></div>}
            {r.age != null && <div><dt>Age</dt><dd>{r.age}</dd></div>}
            {r.instagram && <div><dt>Instagram</dt><dd><a href={r.instagram.url} target="_blank" rel="noopener">{r.instagram.handle}</a></dd></div>}
            {r.team && <div><dt>Team</dt><dd>{r.team}</dd></div>}
          </dl>
          <div className={s.stats}>
            <div><strong>{r.points}</strong><span>Points {r.season}</span></div>
            <div><strong>{r.results.rows.length}</strong><span>Results tracked</span></div>
            <div><strong>{documented} / {documented + w.missing.length}</strong><span>Kit documented</span></div>
          </div>
          {r.achievements.length > 0 && (
            <ul className={s.palmares}>
              {r.achievements.flatMap((g) => (g.items.length ? g.items.map((it) => `${g.label} · ${it}`) : [g.label])).slice(0, 4).map((x, i) => <li key={i}>{x}</li>)}
            </ul>
          )}
        </div>

        {p && (
          <div className={s.board}>
            <div className={`${s.boardPair} ${w.sport === "snowboard" ? s.isSnowboard : ""}`}>
              {sides.map((side) => {
                const src = side === "front" ? p.front : p.back;
                return (
                  <figure key={side} className={s.boardFigure}>
                    {src ? <img src={src} alt={`${p.title} — ${side}`} fetchPriority="high" /> : <DrawnBoard g={p} side={side} />}
                  </figure>
                );
              })}
            </div>
            {both && (
              <div className={s.toggle} role="group" aria-label={`${p.label} view`}>
                {(["pair", "front", "back"] as const).map((k) => (
                  <button key={k} type="button" aria-pressed={view === k} onClick={() => setView(k)}>{k === "pair" ? (w.sport === "snowboard" ? "Both" : "Pair") : k === "front" ? "Front" : "Back"}</button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

/** Une ligne du setup (fixations, chaussures, sac airbag…) : nouvelle catégorie Notion = nouvelle ligne. */
function GearRow({ g, n }: { g: WinterGearView; n: number }) {
  return (
    <article className={s.row}>
      <span className={s.rowNum} aria-hidden="true">{String(n).padStart(2, "0")}</span>
      <div className={s.rowThumb}>{g.image ? <img src={g.image} alt={g.title} loading="lazy" /> : <span aria-hidden="true">{g.label}</span>}</div>
      <div className={s.rowText}>
        <a className={s.rowCat} href={g.href} onClick={spaClick(g.href)}>{g.label}</a>
        <h3>{g.title}</h3>
        {g.detail && <p>{g.detail}</p>}
      </div>
      <div className={s.rowUsage}>{usage(g)}</div>
      <div className={s.rowActions}>
        {g.details && <a className={s.btnDark} href={g.details} target="_blank" rel="noopener">Details</a>}
        {g.amazon && <a className={s.btnLine} href={g.amazon} target="_blank" rel="noopener sponsored">Amazon</a>}
        {!g.details && !g.amazon && <a className={s.btnLine} href={g.href} onClick={spaClick(g.href)}>Compare</a>}
      </div>
    </article>
  );
}

/**
 * Fiche rider ski / snowboard : haut « vitrine » (identité + paire de skis debout, carte du modèle),
 * puis le reste du setup en lignes numérotées, les riders sur le même modèle et les résultats.
 */
export default function WinterRider({ r, w }: { r: RiderView; w: WinterSetupView }) {
  const p = w.primary;
  const [competition, setCompetition] = useState<string | null>(null);
  const active = competition ?? r.results.competitions[0]?.name ?? null;
  const rows = r.results.rows.filter((x) => !active || x.competition === active);
  const own = w.sport === "snowboard" ? "Their board" : "Their skis";

  return (
    <div className={s.root}>
      <Showcase r={r} w={w} />

      <div className="wrap">
        {p ? (
          <section className={s.modelCard} aria-label={own}>
            <div>
              <div className={s.eyebrow}>{own}</div>
              <h2>{p.title}</h2>
              <div className={s.chips}>
                {usage(p) && <span>{usage(p)}</span>}
                <span>{p.label}</span>
                {p.detail && <span>{p.detail}</span>}
              </div>
            </div>
            <div className={s.cardActions}>
              {p.details && <a className={s.btnAccent} href={p.details} target="_blank" rel="noopener">Shop the {w.sport === "snowboard" ? "board" : "skis"}</a>}
              {p.amazon && <a className={s.btnLine} href={p.amazon} target="_blank" rel="noopener sponsored">Amazon</a>}
              <a className={s.btnLine} href={p.href} onClick={spaClick(p.href)}>Compare</a>
            </div>
          </section>
        ) : <p className={s.empty}>No public equipment spec on file yet for this rider.</p>}

        <section className={s.setup} id="equipment-setup" aria-labelledby="winter-setup-title">
          <div className={s.sectionHead}>
            <div><div className={s.eyebrow}>Setup, layer by layer</div><h2 id="winter-setup-title">The rest of the kit</h2></div>
            <a className={s.seeAll} href="/equipment" onClick={spaClick("/equipment")}>All winter equipment →</a>
          </div>
          <div className={s.rows}>
            {w.gear.map((g, i) => <GearRow key={`${g.category}-${g.title}`} g={g} n={i + 1} />)}
            {w.missing.map((label) => (
              <article key={label} className={s.rowEmpty}>
                <span className={s.rowNum} aria-hidden="true">+</span>
                <div><div className={s.rowCat}>{label}</div><p>Not on file yet</p></div>
              </article>
            ))}
          </div>
        </section>

        <div className={s.bottom}>
          {p && w.same.length > 0 && (
            <section className={s.same} aria-label={`Also on the ${p.title}`}>
              <div className={s.eyebrow}>Also on the {p.title}</div>
              <div className={s.sameList}>
                {w.same.map((x) => (
                  <a key={x.slug} href={`/riders/${x.slug}`} onClick={spaClick(`/riders/${x.slug}`)} {...warm(`/data/riders/${x.slug}.json`)}>
                    <img src={`/img/riders/${x.slug}.webp`} alt="" loading="lazy" width={40} height={40} onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} />
                    {x.name}
                  </a>
                ))}
              </div>
            </section>
          )}
          {r.related.length > 0 && (
            <section className={s.related} aria-labelledby="related-riders-title">
              <div className={s.eyebrow} id="related-riders-title">Related winter athletes</div>
              <div className={s.relatedList}>
                {r.related.map((x) => <a key={x.slug} href={`/riders/${x.slug}`} onClick={spaClick(`/riders/${x.slug}`)} {...warm(`/data/riders/${x.slug}.json`)}><strong>{x.name}</strong><span>{x.team ?? "Independent"} · {x.points} pts</span></a>)}
              </div>
            </section>
          )}
        </div>

        <section className={s.results} id="results" aria-labelledby="winter-results-title">
          <div className={s.sectionHead}><div><div className={s.eyebrow}>Season {r.season}</div><h2 id="winter-results-title">Results</h2></div></div>
          {r.results.rows.length > 0 ? (
            <>
              {r.results.competitions.length > 1 && (
                <div className="filters results-filters">
                  {r.results.competitions.map((c) => (
                    <button key={c.name} className={`filter-btn${active === c.name ? " active" : ""}`} type="button" onClick={() => setCompetition(c.name)}>{c.name} ({c.count})</button>
                  ))}
                </div>
              )}
              <div className="results-scroll" tabIndex={0} role="region" aria-label="Results table, horizontally scrollable on small screens">
                <table className="results-table">
                  <caption>{r.name} {r.season} results</caption>
                  <thead><tr><th scope="col">Year</th><th scope="col">Event</th><th scope="col">Final</th><th scope="col">Points</th></tr></thead>
                  <tbody>
                    {rows.map((x, i) => (
                      <tr key={i}>
                        <td>{x.year}</td>
                        <td>{x.href ? <a href={x.href}>{x.event}</a> : x.event}</td>
                        <td className={`result ${x.cls}`.trim()}><span className="rider-stage-result"><strong>{x.f.label}</strong></span></td>
                        <td className="points">{x.points ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : <p className={s.empty}>No {r.season} results recorded yet.</p>}
        </section>
      </div>
    </div>
  );
}
