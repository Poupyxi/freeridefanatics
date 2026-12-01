"use client";
import type { MouseEvent } from "react";
import { useSyncExternalStore } from "react";
import { flushSync } from "react-dom";
import { usePathname } from "next/navigation";
import { fetchJson } from "./use-json";

/**
 * Navigation sans rechargement à l'intérieur d'une section dont les pages sont servies par un gabarit
 * (riders, compétitions). Les liens restent de vrais <a href> : robots, clic droit et « ouvrir dans un onglet »
 * fonctionnent ; seul le clic simple est intercepté. L'historique du navigateur reste cohérent (popstate).
 */
const listeners = new Set<() => void>();
let started = false;

function subscribe(cb: () => void) {
  if (!started) { started = true; addEventListener("popstate", () => listeners.forEach((l) => l())); }
  listeners.add(cb);
  return () => { listeners.delete(cb); };
}

/** Chemin courant (null côté serveur : la vue initiale est alors celle de la coquille). */
export const usePath = (): string | null => {
  // Un <Link> Next (en-tête : Riders, Competitions…) change l'URL sans popstate ni go() : usePathname
  // force alors un nouveau rendu, qui relit location.pathname. Sans lui, la fiche rider restait affichée.
  usePathname();
  return useSyncExternalStore(subscribe, () => location.pathname, () => null);
};

export function go(url: string) {
  const run = () => { history.pushState(null, "", url); listeners.forEach((l) => l()); window.scrollTo(0, 0); };
  const doc = document as Document & { startViewTransition?: (cb: () => void) => { ready?: Promise<unknown>; finished?: Promise<unknown>; updateCallbackDone?: Promise<unknown> } };
  // Pas de transition si l'onglet est masqué ou si l'utilisateur préfère moins d'animation.
  if (doc.startViewTransition && !document.hidden && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const t = doc.startViewTransition(() => flushSync(run));
    // Une transition interrompue rejette ses promesses : sans effet sur la navigation, donc on les ignore.
    t.ready?.catch(() => {}); t.finished?.catch(() => {}); t.updateCallbackDone?.catch(() => {});
  } else run();
}

/** onClick : navigation interne sauf clic modifié (nouvel onglet, etc.). */
export const spaClick = (url: string) => (e: MouseEvent) => {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  go(url);
};

/** Précharge le JSON d'une page au survol, au focus ou au toucher, pour que le clic soit instantané. */
export const warm = (jsonUrl: string) => ({
  onMouseEnter: () => { fetchJson(jsonUrl).catch(() => {}); },
  onFocus: () => { fetchJson(jsonUrl).catch(() => {}); },
  onTouchStart: () => { fetchJson(jsonUrl).catch(() => {}); },
});

/** Met à jour titre et balises de partage après une navigation interne (le HTML initial est déjà correct). */
/**
 * Comme applyMeta, mais garde le titre et la description tant que la vue reste affichée : le routeur Next
 * réécrit la balise <title> de la page (après l'hydratation ou un changement d'URL) par-dessus document.title.
 * Renvoie la fonction de nettoyage de l'effet.
 */
export function pinMeta(m: { title: string; description: string; canonical: string; image?: string }) {
  applyMeta(m);
  const observer = new MutationObserver(() => { if (document.title !== m.title) applyMeta(m); });
  observer.observe(document.head, { subtree: true, childList: true, characterData: true });
  return () => observer.disconnect();
}

export function applyMeta(m: { title: string; description: string; canonical: string; image?: string }) {
  document.title = m.title;
  const set = (sel: string, attr: string, value: string) => { document.querySelector(sel)?.setAttribute(attr, value); };
  set('meta[name="description"]', "content", m.description);
  set('meta[property="og:title"]', "content", m.title);
  set('meta[property="og:description"]', "content", m.description);
  set('meta[name="twitter:title"]', "content", m.title);
  set('meta[name="twitter:description"]', "content", m.description);
  set('link[rel="canonical"]', "href", new URL(m.canonical, location.origin).toString());
  if (m.image) { const abs = new URL(m.image, location.origin).toString(); set('meta[property="og:image"]', "content", abs); set('meta[name="twitter:image"]', "content", abs); }
}
