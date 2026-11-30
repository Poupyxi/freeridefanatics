"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { applyMeta, usePath } from "@/lib/spa-nav";
import { useJson } from "@/lib/use-json";
import { useBodyClass } from "@/lib/body-class";
import type { CompetitionView } from "@/lib/data/competition-view";
import Hub from "./Hub";
import Overview from "./Overview";
import CleanStandings from "./CleanStandings";
import Round from "./Round";

type View = { kind: "hub" } | { kind: "detail"; id: string | null; tab: "overview" | "standings" | "round"; round?: string };

const HUB_META = { title: "Competitions | Riders, Standings & Equipment | RidersFanatics", description: "Choose a competition tracked by RidersFanatics and explore its riders, standings, results and race equipment.", canonical: "/competitions" };

function parse(path: string): View {
  const p = path.replace(/\/+$/, "").split("/").filter(Boolean); // competitions, id, [standings | rounds, slug]
  if (p[0] !== "competitions" || !p[1]) return { kind: "hub" };
  const id = p[1] === "template" ? null : p[1];
  if (p[2] === "standings") return { kind: "detail", id, tab: "standings" };
  if (p[2] === "rounds" && p[3]) return { kind: "detail", id, tab: "round", round: p[3] };
  return { kind: "detail", id, tab: "overview" };
}

/**
 * Section « competitions » : liste, aperçu, classements et manches partagent ce composant, donc naviguer entre
 * elles ne recharge pas la page. `initial` = vue de la coquille servie (le rendu serveur ne connaît pas l'URL).
 */
export default function CompetitionsApp({ initial }: { initial: "hub" | "detail" }) {
  const path = usePath();
  const view: View = path === null ? (initial === "hub" ? { kind: "hub" } : { kind: "detail", id: null, tab: "overview" }) : parse(path);
  const id = view.kind === "detail" ? view.id : null;
  useBodyClass(view.kind === "hub" ? "competitions-page" : view.tab === "standings" ? "competition-standings-page" : view.tab === "round" ? "competition-round-page" : "competition-detail-page");

  const [inline, setInline] = useState<CompetitionView | null>(null);
  useEffect(() => {
    try {
      const el = document.getElementById("rf-data");
      const data: CompetitionView | null = el?.textContent ? JSON.parse(el.textContent) : null;
      // eslint-disable-next-line react-hooks/set-state-in-effect -- le JSON injecté par competition.php n'est lisible que côté client
      if (data?.id) setInline(data);
    } catch { /* repli sur le fetch */ }
  }, []);

  const useInline = !!inline && inline.id === id;
  const fetched = useJson<CompetitionView>(id && !useInline ? `/data/competitions/${id}.json` : null);
  const c = useInline ? inline : fetched.status === "ready" && fetched.data.id === id ? fetched.data : null;

  const first = useRef(true);
  const tab = view.kind === "detail" ? view.tab : null;
  const roundSlug = view.kind === "detail" ? view.round : undefined;
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (view.kind === "hub") { applyMeta(HUB_META); return; }
    if (!c) return;
    const key = tab === "overview" ? "overview" : tab === "standings" ? "standings" : `round:${roundSlug}`;
    const seo = c.seo[key];
    const canonical = `/competitions/${c.id}${tab === "standings" ? "/standings" : tab === "round" ? `/rounds/${roundSlug}` : ""}`;
    if (seo) applyMeta({ title: `${seo.title} | RidersFanatics`, description: seo.description, canonical });
  }, [view.kind, tab, roundSlug, c]);

  if (view.kind === "hub") return <Suspense fallback={null}><Hub /></Suspense>;
  if (!c) {
    const missing = id === null || fetched.status === "missing";
    return (
      <div className="section" style={{ minHeight: "60vh" }}>
        <div className="wrap">{missing ? <><h1>Competition not found</h1><p style={{ marginTop: 16 }}><a className="btn btn-solid" href="/competitions">All competitions</a></p></> : <div aria-busy="true" aria-label="Loading" style={{ minHeight: "50vh" }} />}</div>
      </div>
    );
  }
  if (view.tab === "standings") return <CleanStandings c={c} />;
  if (view.tab === "round") return <Round c={c} slug={view.round!} />;
  return <Overview c={c} />;
}
