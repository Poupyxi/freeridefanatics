"use client";
import { useSyncExternalStore } from "react";

/**
 * Sélection du comparateur, gardée dans le navigateur du visiteur.
 * Même clé et même format que le site.js de la prod : chaque produit est la fiche
 * data-compare-product de build.py (titre, riders, points, podiums, variantes…).
 */
export interface CompareItem {
  id: string; category: string; categoryLabel: string; brand: string; model: string; title: string;
  points: number; riderCount: number; podiums?: number; wins?: number; variants?: string[];
  riders: { name: string; url: string }[]; teams: string[]; image: string; productUrl: string; competition?: string;
}

const KEY = "rf_equipment_compare_v1";
export const MAX_COMPARE = 4;
const listeners = new Set<() => void>();
let snapshot: CompareItem[] = [];
let loaded = false;

const valid = (x: unknown): x is CompareItem =>
  !!x && typeof x === "object" && typeof (x as CompareItem).id === "string" && typeof (x as CompareItem).category === "string" && typeof (x as CompareItem).title === "string";

function load() {
  if (loaded) return;
  loaded = true;
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    snapshot = Array.isArray(raw) ? raw.filter(valid).slice(0, MAX_COMPARE) : [];
  } catch { snapshot = []; }
}
function save(next: CompareItem[]) {
  snapshot = next.slice(0, MAX_COMPARE);
  try { localStorage.setItem(KEY, JSON.stringify(snapshot)); } catch { /* stockage indisponible */ }
  listeners.forEach((l) => l());
}

export type ToggleResult = "added" | "removed" | "full" | "restarted";

/** Ajoute ou retire un produit ; une autre catégorie redémarre la sélection (comme la prod). */
export function toggleCompare(item: CompareItem): ToggleResult {
  load();
  if (snapshot.some((x) => x.id === item.id)) { save(snapshot.filter((x) => x.id !== item.id)); return "removed"; }
  if (snapshot.length && snapshot[0].category !== item.category) { save([item]); return "restarted"; }
  if (snapshot.length >= MAX_COMPARE) return "full";
  save([...snapshot, item]);
  return "added";
}
export const removeCompare = (id: string) => { load(); save(snapshot.filter((x) => x.id !== id)); };
export const clearCompare = () => { load(); save([]); };

const EMPTY: CompareItem[] = [];
export function useCompare(): CompareItem[] {
  return useSyncExternalStore(
    (cb) => {
      load(); listeners.add(cb);
      const on = (e: StorageEvent) => { if (e.key === KEY) { loaded = false; load(); cb(); } };
      window.addEventListener("storage", on);
      return () => { listeners.delete(cb); window.removeEventListener("storage", on); };
    },
    () => { load(); return snapshot; },
    () => EMPTY,
  );
}
