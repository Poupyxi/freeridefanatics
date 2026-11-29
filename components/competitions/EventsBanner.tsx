"use client";
import "@/app/legacy/uci-tour.css";
import { createElement, useEffect } from "react";
import type { CompetitionView } from "@/lib/data/competition-view";

/**
 * Bannière des étapes (élément <uci-iconic-tour>, dessin animé des 9 étapes de la Coupe du monde).
 * Le script est servi depuis /js/uci-iconic-tour.js ; les étapes avec résultats deviennent des liens
 * (data-pages : nom de l'étape -> page de la manche), les autres restent sans lien.
 */
export default function EventsBanner({ c }: { c: CompetitionView }) {
  useEffect(() => {
    if (customElements.get("uci-iconic-tour") || document.querySelector('script[data-uci-tour]')) return;
    const s = document.createElement("script");
    s.src = "/js/uci-iconic-tour.js";
    s.async = true;
    s.dataset.uciTour = "1";
    document.head.appendChild(s);
  }, []);
  const pages = Object.fromEntries(c.rounds.map((r) => [r.name, `/competitions/${c.id}/rounds/${r.slug}`]));
  return (
    <section className="uci-events-banner uci-tour-in-header" id="events" aria-label={`${c.season} UCI Downhill World Cup events`}>
      {createElement("uci-iconic-tour", { "data-pages": JSON.stringify(pages) })}
    </section>
  );
}
