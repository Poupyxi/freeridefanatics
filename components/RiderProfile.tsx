"use client";
import { useEffect, useRef, useState } from "react";
import { spaClick, warm } from "@/lib/spa-nav";
import Picture from "./Picture";
import ZoomImage from "./ZoomImage";
import dynamic from "next/dynamic";
import { useJson } from "@/lib/use-json";
import { IS_PREPROD_CLIENT } from "@/lib/site-public";
import RiderGlassMenu, { type NavEntry } from "./riders/RiderGlassMenu";
import mobile from "./riders/RiderMobile.module.css";
import BikeBuild from "./riders/BikeBuild";
import WinterSetup from "./riders/WinterRider";
import type { EquipGroupView, RiderView } from "@/lib/data/rider-view";

/** SVG exacts d'EQUIP_GROUP_ICONS (build.py). */
const ICONS: Record<EquipGroupView["icon"], string> = {
  "Chassis": "<path d=\"M6 24 L16 8 L26 24 L16 20 Z\"/><circle cx=\"6\" cy=\"24\" r=\"3\"/><circle cx=\"26\" cy=\"24\" r=\"3\"/>",
  "Cockpit": "<path d=\"M6 10 H26 M6 10 V15 M26 10 V15 M16 10 V26\"/>",
  "Drivetrain": "<circle cx=\"16\" cy=\"16\" r=\"10\"/><circle cx=\"16\" cy=\"16\" r=\"3\"/><path d=\"M16 6 V2 M16 30 V26 M6 16 H2 M30 16 H26\"/>",
  "Wheels & Tyres": "<circle cx=\"16\" cy=\"16\" r=\"12\"/><circle cx=\"16\" cy=\"16\" r=\"2\"/><path d=\"M16 16 L16 4 M16 16 L25 22 M16 16 L7 22\"/>",
  "Protection": "<path d=\"M16 3 L27 7 V15 C27 22 22 27 16 30 C10 27 5 22 5 15 V7 Z\"/>",
  "Other": "<path d=\"M8 9 H24 M16 9 V23 M11 23 H21\"/><circle cx=\"16\" cy=\"9\" r=\"3\"/>"
};
// Chargé à la demande : la production (sans bouton de partage) ne télécharge jamais ce code.
const ShareDialog = dynamic(() => import("./ShareDialog"), { ssr: false });

/** Nom de la team avec son logo (team_identity_html de la prod). */
function TeamIdentity({ team, logo }: { team: string; logo?: { src: string; negative: boolean } | null }) {
  return (
    <span className="team-identity">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {logo && <img className={`team-identity-logo${logo.negative ? " team-identity-logo-negative" : ""}`} src={logo.src} alt="" loading="lazy" width={44} height={44} />}
      <strong>{team}</strong>
    </span>
  );
}

/** Fiche winter reprise de la prod : HTML exporté par export_competition_pages.py, animations « reveal » affichées. */
function WinterRider({ html }: { html: string }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => { root.current?.querySelectorAll(".reveal").forEach((x) => x.classList.add("in-view")); }, [html]);
  return <div className="section winter-rider-page" style={{ paddingTop: 18 }} ref={root} dangerouslySetInnerHTML={{ __html: html }} />;
}

const anchorOf = (v: string) => v.toLowerCase().trim().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "section";


/**
 * Fiche rider VTT (balisage et classes d'origine). Les données viennent du <script id="rf-data"> injecté par
 * rider.php à la première visite, sinon de /data/riders/<slug>.json (navigation interne : déjà préchargé au survol).
 * Aucune page n'est générée par rider.
 */
export default function RiderProfile({ slug }: { slug: string | null }) {
  const [inline, setInline] = useState<RiderView | null>(null);
  const [competition, setCompetition] = useState<string | null>(null);
  // Coquille HTML (rider.php) : pas de « Rider not found » avant que le client ait lu l'URL.
  const [mounted, setMounted] = useState(false);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- marque la fin de l'hydratation
  useEffect(() => setMounted(true), []);

  useEffect(() => {
    try {
      const el = document.getElementById("rf-data");
      const data: RiderView | null = el?.textContent ? JSON.parse(el.textContent) : null;
      // eslint-disable-next-line react-hooks/set-state-in-effect -- le JSON injecté n'est lisible que côté client
      if (data && data.slug === slug) setInline(data);
    } catch { /* repli sur le fetch */ }
  }, [slug]);

  const fetched = useJson<RiderView>(slug && !(inline && inline.slug === slug) ? `/data/riders/${slug}.json` : null);
  const r = inline && inline.slug === slug ? inline : fetched.status === "ready" && fetched.data.slug === slug ? fetched.data : null;

  if (!r) {
    const notFound = (mounted && slug === null) || fetched.status === "missing";
    return (
      <div className="section" style={{ paddingTop: 18, minHeight: "60vh" }}>
        <div className="wrap">
          {notFound ? (<><h1>Rider not found</h1><p style={{ marginTop: 16 }}><a href="/riders" className="btn btn-solid" onClick={spaClick("/riders")}>All riders</a></p></>) : <div aria-busy="true" aria-label="Loading rider" style={{ minHeight: "50vh" }} />}
        </div>
      </div>
    );
  }

  // Rider ski / snowboard : fiche de la prod (build_winter_rider_page), équipement winter compris.
  if (r.winter) return <WinterSetup r={r} w={r.winter} />;
  if (r.prodHtml) return <WinterRider html={r.prodHtml} />;

  const activeComp = competition ?? r.results.competitions[0]?.name ?? null;
  const rows = r.results.rows.filter((x) => !activeComp || x.competition === activeComp);
  const portrait = r.hero ?? r.photo;

  // Ancres : sections réellement présentes (comme l'original, jamais de lien vers une section vide).
  const bannerSlot = (s: "frame" | "fork" | "shock") => r.banner.find((b) => b.slot === s);
  const menu: NavEntry[] = [
    { label: "Rider", id: "rider-profile" },
    ...(["frame", "fork", "shock"] as const).filter(bannerSlot).map((s) => ({ label: s === "shock" ? "Rear shock" : s === "frame" ? "Frame" : "Fork", id: `equipment-${s}` })),
    ...r.groups.map((g) => ({ label: g.name, id: `equipment-${anchorOf(g.name)}` })),
    ...(!r.groups.length && !r.banner.length && r.teamBikes?.length ? [{ label: "Team bike", id: "equipment-team-bike" }] : []),
    ...(r.results.rows.length ? [{ label: "Results", id: "results" }] : []),
  ];

  return (
    <div className={`section ${mobile.root}`} style={{ paddingTop: 18 }}>
      <div className="wrap">
        <div className="rider-hero" id="rider-profile">
          <div className="photo">
            {portrait ? <Picture image={portrait} alt={r.name} priority sizes="(max-width: 800px) 100vw, 50vw" /> : <span className="initials">{r.initials}</span>}
          </div>
          <div>
            <h1>{r.name}</h1>
            <div className="rider-meta">
              {r.country && <div className="item"><span>Country</span>{r.country}</div>}
              {r.hometown && <div className="item"><span>Hometown</span>{r.hometown}</div>}
              {r.age != null && <div className="item"><span>Age</span>{r.age}</div>}
              {r.born && <div className="item"><span>Born</span>{r.born}</div>}
              {r.instagram && <div className="item"><span>Instagram</span><a className="ig-link" href={r.instagram.url} target="_blank" rel="noopener">{r.instagram.handle}</a></div>}
              {r.team && <div className="item rider-team"><span>Team</span><TeamIdentity team={r.team} logo={r.teamLogo} /></div>}
            </div>
            {/* Palmarès par compétition, comme la prod (listes imbriquées rider-palmares-list). */}
            {r.achievements.length > 0 && (r.achievements.some((g) => g.items.length) ? (
              <div className="rider-bio rider-bio-structured">
                <h2 className="rider-palmares-title">Achievements</h2>
                <ul className="rider-palmares-list">
                  {r.achievements.map((g, i) => g.items.length
                    ? <li key={i} className="palmares-group">{g.label}<ul>{g.items.map((it, j) => <li key={j}>{it}</li>)}</ul></li>
                    : <li key={i}>{g.label}</li>)}
                </ul>
              </div>
            ) : <ul className="rider-bio rider-bio-legacy">{r.achievements.map((g, i) => <li key={i}>{g.label}</li>)}</ul>)}
            {/* Comme l'original : le partage « bike check » n'existe qu'en préproduction. */}
            {IS_PREPROD_CLIENT && <div style={{ marginTop: 16 }}>
              <ShareDialog
                label="Share bike check"
                filename={`${r.slug}-bike-check.png`}
                url={`${location.origin}/riders/${r.slug}`}
                caption={`${r.name}'s race setup on RidersFanatics`}
                spec={{
                  eyebrow: "Bike check", title: r.name, subtitle: [r.team, r.country].filter(Boolean).join(" · "),
                  photoSrc: r.photo?.src, footer: "ridersfanatics.com",
                  rows: r.flat.slice(0, 12).map((e) => ({ left: e.label, sub: e.category })),
                }}
              />
            </div>}
          </div>
        </div>


        {r.banner.length > 0 && <BikeBuild parts={r.banner} />}

        {/* Aucun équipement lié dans Notion : vélo de la team, saison par saison (dossier Drive « Team bike »). */}
        {r.groups.length === 0 && r.banner.length === 0 && (r.teamBikes?.length ? (
          <div className="team-bikes" id="equipment-team-bike">
            {r.teamBikes.map((b) => (
              <figure className="team-bike" key={b.image.src}>
                <div className="team-bike-photo"><Picture image={b.image} alt={`${b.team} team bike ${b.year}`} sizes="(max-width: 800px) 100vw, 60vw" /></div>
                <figcaption><span className="label">Team bike · {b.year}</span><strong>{b.label}</strong><span className="team-bike-team"><TeamIdentity team={b.team} logo={b.logo} /></span><small>Team issue bike. {r.name}&apos;s exact setup is not on file yet.</small></figcaption>
              </figure>
            ))}
          </div>
        ) : <p style={{ color: "var(--muted)", fontSize: 14 }}>No public equipment spec on file yet for this rider.</p>)}
        {r.groups.map((g, gi) => (
          <div className="equip-group" key={g.name} id={`equipment-${anchorOf(g.name)}`}>
            <div className="equip-group-head">
              <span className="icon"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true" dangerouslySetInnerHTML={{ __html: ICONS[g.icon] }} /></span>
              <div><div className="idx">{g.icon === "Other" ? "Other" : `${String(gi + 1).padStart(2, "0")} / ${String(r.groups.filter((x) => x.icon !== "Other").length).padStart(2, "0")}`}</div><h3>{g.name}</h3></div>
            </div>
            <div className="equip-grid">
              {g.items.map((it, i) => (
                <div className="equip-item" key={i}>
                  {it.image && <span className="equip-thumb"><ZoomImage image={it.image} alt={it.title} sizes="120px" /></span>}
                  <div>
                    <a className="cat" href={`/equipment/${it.categorySlug}`}>{it.category}</a>
                    <h4>{it.title}</h4>
                    {it.detail && <div className="detail">{it.detail}</div>}
                  </div>
                  {(it.details || it.amazon) && (
                    <div className="equip-actions">
                      {it.details && <a className="shop-btn" href={it.details} target="_blank" rel="noopener">Details</a>}
                      {it.amazon && <a className="shop-btn amazon-btn" href={it.amazon} target="_blank" rel="noopener sponsored">Amazon</a>}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}


        {r.results.rows.length > 0 && (
          <>
            <div className="section-head" style={{ borderBottom: "none", margin: "48px 0 24px" }}>
              <div><div className="label">Season {r.season}</div><h2>Results</h2></div>
            </div>
            <div className="filters results-filters">
              {r.results.competitions.map((c) => (
                <button key={c.name} className={`filter-btn${activeComp === c.name ? " active" : ""}`} type="button" onClick={() => setCompetition(c.name)}>{c.name} ({c.count})</button>
              ))}
            </div>
            <div className="results-scroll" id="results" tabIndex={0} role="region" aria-label="Race results table, horizontally scrollable on small screens">
              <table className="results-table">
                <caption>{r.name} {r.season} race results</caption>
                <thead><tr><th scope="col">Year</th><th scope="col">Event</th><th scope="col">Qualifier</th><th scope="col">Final</th><th scope="col">Points</th></tr></thead>
                <tbody>
                  {rows.map((x, i) => (
                    <tr key={i}>
                      <td>{x.year}</td>
                      <td>{x.href ? <a href={x.href}>{x.event}</a> : x.event}</td>
                      <td className="result"><span className="rider-stage-result"><strong>{x.q.label}</strong>{x.q.points != null && <small>{x.q.points} pts</small>}</span></td>
                      <td className={`result ${x.cls}`.trim()}><span className="rider-stage-result"><strong>{x.f.label}</strong>{x.f.points != null && <small>{x.f.points} pts</small>}</span></td>
                      <td className="points">{x.points ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {r.related.length > 0 && (
          <section className="rider-related" id="related-riders" aria-labelledby="related-riders-title">
            <div className="section-head"><div><div className="label">Continue exploring</div><h2 id="related-riders-title">Related {r.season} downhill riders</h2></div><a className="see-all" href="/riders" onClick={spaClick("/riders")}>All riders →</a></div>
            <div className="rider-related-grid">
              {r.related.map((x) => <a key={x.slug} href={`/riders/${x.slug}`} onClick={spaClick(`/riders/${x.slug}`)} {...warm(`/data/riders/${x.slug}.json`)}><strong>{x.name}</strong><span>{x.team ?? "Privateer"} · {x.points} pts</span></a>)}
            </div>
          </section>
        )}
      </div>
      <RiderGlassMenu key={r.slug} entries={menu} />
    </div>
  );
}
