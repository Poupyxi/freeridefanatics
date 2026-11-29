"use client";
import { useSyncExternalStore } from "react";

const KEY = "rf_equipment_compare_v1";
const listeners = new Set<() => void>();
let snapshot: string[] = [];
let loaded = false;

function load() {
  if (loaded) return;
  loaded = true;
  try { snapshot = JSON.parse(localStorage.getItem(KEY) ?? "[]"); } catch { snapshot = []; }
}
function save(next: string[]) {
  snapshot = next;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* stockage indisponible */ }
  listeners.forEach((l) => l());
}

export const MAX_COMPARE = 4;
export const toggleCompare = (id: string) => {
  load();
  if (snapshot.includes(id)) save(snapshot.filter((x) => x !== id));
  else if (snapshot.length < MAX_COMPARE) save([...snapshot, id]);
};
export const clearCompare = () => { load(); save([]); };

const EMPTY: string[] = [];
export function useCompare(): string[] {
  return useSyncExternalStore(
    (cb) => { load(); listeners.add(cb); const on = (e: StorageEvent) => { if (e.key === KEY) { loaded = false; load(); cb(); } }; window.addEventListener("storage", on); return () => { listeners.delete(cb); window.removeEventListener("storage", on); }; },
    () => { load(); return snapshot; },
    () => EMPTY,
  );
}
