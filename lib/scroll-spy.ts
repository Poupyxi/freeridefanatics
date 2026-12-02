"use client";
import { useEffect, useState } from "react";

/**
 * Section active selon le défilement : la dernière dont le haut a passé la ligne de lecture.
 * Throttlé par requestAnimationFrame ; `ids` dans l'ordre d'apparition dans la page.
 */
export function useScrollSpy(ids: string[], offset = 150): string | null {
  const [active, setActive] = useState<string | null>(ids[0] ?? null);
  const key = ids.join("|");
  useEffect(() => {
    let raf = 0;
    const list = key ? key.split("|") : [];
    const compute = () => {
      raf = 0;
      let current = list[0] ?? null;
      for (const id of list) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= offset) current = id;
      }
      // en bas de page, la dernière section est considérée active même si elle est courte
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4 && list.length) current = list[list.length - 1];
      setActive(current);
    };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(compute); };
    compute();
    addEventListener("scroll", onScroll, { passive: true });
    addEventListener("resize", onScroll);
    return () => { removeEventListener("scroll", onScroll); removeEventListener("resize", onScroll); if (raf) cancelAnimationFrame(raf); };
  }, [key, offset]);
  return active;
}

/** Défilement doux vers une section (sans changer l'URL, qui appartient à la navigation de la page). */
export function scrollToId(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}
