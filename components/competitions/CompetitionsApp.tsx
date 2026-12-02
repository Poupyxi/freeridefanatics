"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { applyMeta, pinMeta, usePath } from "@/lib/spa-nav";
import { useJson } from "@/lib/use-json";
import { useBodyClass } from "@/lib/body-class";
import type { CompetitionView } from "@/lib/data/competition-view";
import Hub from "./Hub";
import { useSeason } from "@/components/SeasonSwitch";
import Overview from "./Overview";
import CleanStandings from "./CleanStandings";
import Round from "./Round";
import ProdPage from "./ProdPage";

type View = { kind: "hub" } | { kind: "detail"; id: string | null; tab: "overview" | "standings" | "riders" | "round"; round?: string };

// Titre de /winter/competitions.html de la prod, pour l'accueil des compétitions en mode hiver.
const WINTER_HUB_META = { title: "Ski & Snowboard Competitions | Riders, Standings & Equipment | RidersFanatics", description: "Choose a competition tracked by RidersFanatics and explore its riders, standings, results and race equipment.", canonical: "/competitions" };
const HUB_META = { title: "Competitions | Riders, Standings & Equipment | RidersFanatics", description: "Choose a competition tracked by RidersFanatics and explore its riders, standings, results and race equipment.", canonical: "/competitions" };

function parse(path: string): View {
  const p = path.replace(/\/+$/, "").split("/").filter(Boolean); // competitions, id, [standings | rounds, slug]
  if (p[0] !== "competitions" || !p[1]) return { kind: "hub" };
  const id = p[1] === "template" ? null : p[1];
  if (p[2] === "standings") return { kind: "detail", id, tab: "standings" };
  if (p[2] === "riders") return { kind: "detail", id, tab: "riders" };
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
  // Coquille HTML (competition.php) : pas de « Competition not found » avant que le client ait lu l'URL.
  const [mounted, setMounted] = useState(false);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- marque la fin de l'hydratation
  useEffect(() => setMounted(true), []);
  useBodyClass(view.kind === "hub" ? "competitions-page" : view.tab === "standings" ? "competition-standings-page" : view.tab === "riders" ? "competition-riders-page" : view.tab === "round" ? "competition-round-page" : "competition-detail-page");

  const [inline, setInline] = useState<CompetitionView | null>(null);
  useEffect(() => {
    try {
      const el = document.getElementById("rf-data");
      const data: CompetitionView | null = el?.textContent ? JSON.parse(el.textContent) : null;
      // eslint-disable-next-line react-hooks/set-state-in-effect -- le JSON injecté par competition.php n'est lisible que côté client
      if (data?.id) setInline(data);
    } catch { /* repli sur le fetch */ }
  }, []);

  const tabNow = view.kind === "detail" ? view.tab : null;
  const roundNow = view.kind === "detail" ? view.round : undefined;
  // competition.php n'injecte que la page prod demandée : pour une autre vue, on relit le JSON complet.
  const hasView = (x: CompetitionView) => !x.pagesPartial || !x.pages
    || (tabNow === "round" ? !!x.pages.rounds[roundNow ?? ""] : tabNow === "overview" ? !!x.pages.season : tabNow === "riders" ? !!x.pages.riders : !!x.pages.standings);
  const useInline = !!inline && inline.id === id && hasView(inline);
  const fetched = useJson<CompetitionView>(id && !useInline ? `/data/competitions/${id}.json` : null);
  const c = useInline ? inline : fetched.status === "ready" && fetched.data.id === id ? fetched.data : null;

  // Accueil des compétitions : titre de la saison affichée (la bascule hiver change aussi le titre de l'onglet).
  const winter = useSeason() === "winter";
  useEffect(() => {
    if (view.kind !== "hub") return;
    if (!winter) { applyMeta(HUB_META); return; }
    return pinMeta(WINTER_HUB_META);
  }, [winter, view.kind]);

  const first = useRef(true);
  const tab = view.kind === "detail" ? view.tab : null;
  const roundSlug = view.kind === "detail" ? view.round : undefined;
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (view.kind === "hub") return; // titre de l'accueil : effet ci-dessous
    if (!c) return;
    const key = tab === "round" ? `round:${roundSlug}` : tab!;
    const seo = c.seo[key];
    const canonical = `/competitions/${c.id}${tab === "round" ? `/rounds/${roundSlug}` : tab === "overview" ? "" : `/${tab}`}`;
    if (seo) applyMeta({ title: seo.absolute ? seo.title : `${seo.title} | RidersFanatics`, description: seo.description, canonical });
  }, [view.kind, tab, roundSlug, c]);

  if (view.kind === "hub") return <Suspense fallback={null}><Hub /></Suspense>;
  if (!c) {
    const missing = (mounted && id === null) || fetched.status === "missing";
    return (
      <div className="section" style={{ minHeight: "60vh" }}>
        <div className="wrap">{missing ? <><h1>Competition not found</h1><p style={{ marginTop: 16 }}><a className="btn btn-solid" href="/competitions">All competitions</a></p></> : <div aria-busy="true" aria-label="Loading" style={{ minHeight: "50vh" }} />}</div>
      </div>
    );
  }
  if (c.pages) {
    const page = view.tab === "overview" ? c.pages.season : view.tab === "riders" ? c.pages.riders : view.tab === "standings" ? c.pages.standings : c.pages.rounds[view.round!];
    const stagePages = Object.fromEntries(c.rounds.map((r) => [r.name, `/competitions/${c.id}/rounds/${r.slug}`]));
    if (page) return <ProdPage key={path ?? ""} html={page.html} competitionId={c.id} stagePages={stagePages} />;
  }
  if (view.tab === "riders") return <div className="section" style={{ minHeight: "60vh" }}><div className="wrap"><h1>Page not found</h1></div></div>;
  if (view.tab === "standings") return <CleanStandings c={c} />;
  if (view.tab === "round") return <Round c={c} slug={view.round!} />;
  return <Overview c={c} />;
}
