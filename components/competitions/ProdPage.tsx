"use client";
import "@/app/legacy/uci-tour.css";
import "@/app/legacy/ranking-share.css";
import { useEffect, useLayoutEffect, useRef } from "react";
import { go } from "@/lib/spa-nav";
import { hidePastCalendarCtas } from "@/lib/calendar-cta";

/**
 * Page compétition rendue par build.py (identique à la prod), exportée par
 * pipeline/scripts/export_competition_pages.py. Le HTML est statique : ce composant
 * rebranche les comportements de l'ancien site.js (filtres, classements, apparition des cartes,
 * bannière des étapes UCI) et la navigation interne entre les vues de la compétition.
 */
export default function ProdPage({ html, competitionId, stagePages = NO_PAGES }: { html: string; competitionId?: string; stagePages?: Record<string, string> }) {
  const root = useRef<HTMLDivElement>(null);
  // Avant le premier affichage : pas de bouton « Add to calendar » pour une saison terminée.
  useLayoutEffect(() => {
    if (root.current) hidePastCalendarCtas(root.current);
  }, [html]);
  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const cleanups: (() => void)[] = [];
    const on = <K extends keyof HTMLElementEventMap>(t: EventTarget, type: K, fn: (e: HTMLElementEventMap[K]) => void) => {
      t.addEventListener(type, fn as EventListener);
      cleanups.push(() => t.removeEventListener(type, fn as EventListener));
    };

    // Cartes « reveal » : visibles dès l'affichage (l'ancien site les faisait apparaître au scroll).
    el.querySelectorAll(".reveal").forEach((x) => x.classList.add("in-view"));

    riderFilters(el, on);
    standings(el, on);
    uciBanner(el, stagePages);
    cleanups.push(rankingShare(el));

    // Liens vers les autres vues de la même compétition : navigation sans rechargement.
    if (competitionId) on(el, "click", (e) => {
      const a = (e.target as Element).closest("a");
      if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target || a.hasAttribute("download")) return;
      const href = a.getAttribute("href") ?? "";
      const url = new URL(href, location.href);
      if (url.origin !== location.origin || !url.pathname.startsWith(`/competitions/${competitionId}`)) return;
      if (url.pathname === location.pathname && url.hash) return; // ancre dans la page
      e.preventDefault();
      go(url.pathname + url.search + url.hash);
    });

    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
    return () => cleanups.forEach((f) => f());
  }, [html, competitionId, stagePages]);

  // data-pages doit être présent avant l'insertion : l'élément déjà défini lit l'attribut dès sa création.
  const pages = JSON.stringify(stagePages).replace(/&/g, "&amp;").replace(/"/g, "&quot;");
  const markup = html.replace("<uci-iconic-tour>", `<uci-iconic-tour data-pages="${pages}">`);
  return <div ref={root} className="prod-competition-page" dangerouslySetInnerHTML={{ __html: markup }} />;
}

const NO_PAGES: Record<string, string> = {};

type On = <K extends keyof HTMLElementEventMap>(t: EventTarget, type: K, fn: (e: HTMLElementEventMap[K]) => void) => void;

/** Filtres et recherche de la page Athletes (site.js « rider-filters »). */
function riderFilters(el: HTMLElement, on: On) {
  const grid = el.querySelector("[data-rider-grid]");
  if (!grid) return;
  const cards = [...grid.querySelectorAll<HTMLElement>(".rider-card")];
  const buttons = [...el.querySelectorAll<HTMLElement>("[data-filter]")];
  const search = el.querySelector<HTMLInputElement>("input[data-search]");
  let active = "all";
  const apply = () => {
    const term = (search?.value ?? "").trim().toLowerCase();
    for (const card of cards) {
      const sports = (card.getAttribute("data-sports") ?? "").split(/\s+/).filter(Boolean);
      const okFilter = active === "all" || card.getAttribute("data-category") === active || sports.includes(active);
      const okSearch = !term || (card.getAttribute("data-search") ?? "").includes(term);
      card.style.display = okFilter && okSearch ? "" : "none";
    }
  };
  for (const b of buttons) {
    on(b, "click", () => {
      buttons.forEach((x) => { x.classList.remove("active"); x.setAttribute("aria-pressed", "false"); });
      b.classList.add("active");
      b.setAttribute("aria-pressed", "true");
      active = b.getAttribute("data-filter") ?? "all";
      apply();
    });
  }
  if (search) on(search, "input", apply);
}

/** Classements et résultats : catégorie, épreuve, phase et recherche (site.js « standings »). */
function standings(el: HTMLElement, on: On) {
  const blocks = [...el.querySelectorAll<HTMLElement>("[data-standings]")];
  if (!blocks.length) return;
  const groupBar = el.querySelector<HTMLElement>("[data-standings-filters]");
  const compBar = el.querySelector<HTMLElement>("[data-standings-comp-filters]");
  const stageBar = el.querySelector<HTMLElement>("[data-standing-stage-filters]");
  const search = el.querySelector<HTMLInputElement>("[data-standings-search]");
  const activeOf = (bar: HTMLElement | null, attr: string) => {
    if (!bar) return null;
    const b = bar.querySelector(".filter-btn.active") ?? bar.querySelector(".filter-btn");
    return b?.getAttribute(attr) ?? null;
  };
  const render = () => {
    const comp = activeOf(compBar, "data-standings-comp");
    if (groupBar && comp) {
      const available = blocks.filter((b) => b.getAttribute("data-competition") === comp).map((b) => b.getAttribute("data-standings"));
      const groupButtons = [...groupBar.querySelectorAll<HTMLButtonElement>(".filter-btn")];
      groupButtons.forEach((b) => { b.hidden = !available.includes(b.getAttribute("data-standings-group")); });
      const current = groupBar.querySelector<HTMLButtonElement>(".filter-btn.active");
      if (!current || current.hidden) {
        groupButtons.forEach((b) => { b.classList.remove("active"); b.setAttribute("aria-selected", "false"); });
        const first = groupButtons.find((b) => !b.hidden);
        if (first) { first.classList.add("active"); first.setAttribute("aria-selected", "true"); }
      }
    }
    const group = activeOf(groupBar, "data-standings-group");
    const stage = activeOf(stageBar, "data-standing-stage");
    const term = (search?.value ?? "").trim().toLowerCase();
    for (const b of blocks) {
      const shown = (!group || b.getAttribute("data-standings") === group)
        && (!comp || b.getAttribute("data-competition") === comp)
        && (!stage || b.getAttribute("data-standing-stage") === stage);
      b.classList.toggle("is-shown", shown);
      let visible = 0;
      b.querySelectorAll<HTMLElement>("[data-standing-row]").forEach((row) => {
        const match = !term || (row.getAttribute("data-search") ?? "").includes(term);
        row.hidden = !match;
        if (match) visible++;
      });
      const empty = b.querySelector<HTMLElement>(".standings-empty");
      if (empty) empty.hidden = visible !== 0;
      b.querySelectorAll<HTMLElement>(".standings-scroll").forEach((s) => { s.hidden = visible === 0; });
    }
  };
  for (const [bar, attr] of [[groupBar, "data-standings-group"], [compBar, "data-standings-comp"], [stageBar, "data-standing-stage"]] as const) {
    if (!bar) continue;
    bar.querySelectorAll<HTMLElement>(".filter-btn").forEach((btn) => {
      if (!btn.hasAttribute(attr)) return;
      on(btn, "click", () => {
        bar.querySelectorAll(".filter-btn").forEach((b) => {
          b.classList.remove("active");
          if (b.hasAttribute("aria-selected")) b.setAttribute("aria-selected", "false");
        });
        btn.classList.add("active");
        if (btn.hasAttribute("aria-selected")) btn.setAttribute("aria-selected", "true");
        render();
      });
    });
  }
  for (const bar of [groupBar, stageBar]) {
    if (!bar) continue;
    on(bar, "keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      const tabs = [...bar.querySelectorAll<HTMLElement>('[role="tab"]')];
      const i = tabs.indexOf(document.activeElement as HTMLElement);
      if (i < 0) return;
      e.preventDefault();
      const next = tabs[(i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length];
      next.focus();
      next.click();
    });
  }
  if (search) on(search, "input", render);
  for (const b of blocks) {
    const scroller = b.querySelector<HTMLElement>(".standings-scroll");
    const hint = b.querySelector<HTMLElement>(".standings-swipe");
    if (!scroller || !hint) continue;
    const update = () => hint.classList.toggle("is-complete", scroller.scrollLeft + scroller.clientWidth >= scroller.scrollWidth - 4);
    on(scroller, "scroll", update);
    update();
  }
  render();
}

/** Bannière animée des étapes UCI : les étapes avec une page deviennent des liens. */
function uciBanner(el: HTMLElement, pages: Record<string, string>) {
  const tour = el.querySelector("uci-iconic-tour");
  if (!tour) return;
  if (!tour.hasAttribute("data-pages")) tour.setAttribute("data-pages", JSON.stringify(pages));
  if (customElements.get("uci-iconic-tour") || document.querySelector("script[data-uci-tour]")) return;
  const s = document.createElement("script");
  s.src = "/js/uci-iconic-tour.js";
  s.async = true;
  s.dataset.uciTour = "1";
  document.head.appendChild(s);
}

type RankingShare = { mount: (root: HTMLElement) => () => void };

/**
 * Boutons « Share » (image de la compétition, de l'épreuve ou du classement) repris de l'ancienne
 * préprod : public/js/ranking-share.js, chargé seulement si build.py a écrit ses données (préprod).
 */
function rankingShare(el: HTMLElement): () => void {
  if (!el.querySelector("#ranking-share-data")) return () => {};
  const w = window as Window & { RFRankingShare?: RankingShare };
  let unmount: (() => void) | null = null;
  let active = true;
  const run = () => { if (active && !unmount && w.RFRankingShare) unmount = w.RFRankingShare.mount(el); };
  if (w.RFRankingShare) run();
  else {
    document.addEventListener("rf-ranking-share-ready", run, { once: true });
    if (!document.querySelector("script[data-ranking-share]")) {
      const s = document.createElement("script");
      s.src = "/js/ranking-share.js";
      s.async = true;
      s.dataset.rankingShare = "1";
      document.head.appendChild(s);
    }
  }
  return () => { active = false; document.removeEventListener("rf-ranking-share-ready", run); unmount?.(); };
}
