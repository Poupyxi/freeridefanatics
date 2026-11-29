"use client";
import { useEffect, useState } from "react";

export type Loaded<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "missing" } | { status: "error" };

/** Une seule requête par URL et par session ; le cache HTTP du navigateur prend le relais ensuite. */
const requests = new Map<string, Promise<unknown | null>>();
const values = new Map<string, unknown>();

/** Charge un JSON (null si 404). Utilisable aussi pour précharger : fetchJson(url) sans attendre. */
export function fetchJson<T>(url: string): Promise<T | null> {
  let p = requests.get(url);
  if (!p) {
    p = fetch(url)
      .then((r) => (r.status === 404 ? null : r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((d) => { values.set(url, d); return d; })
      .catch((e) => { requests.delete(url); throw e; });
    requests.set(url, p);
  }
  return p as Promise<T | null>;
}

export function useJson<T>(url: string | null): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({ status: "loading" });
  useEffect(() => {
    if (!url) return;
    let live = true;
    /* eslint-disable react-hooks/set-state-in-effect -- l'état dépend d'une requête asynchrone ou du cache mémoire */
    if (values.has(url) && values.get(url) !== null) { setState({ status: "ready", data: values.get(url) as T }); return; }
    setState({ status: "loading" });
    /* eslint-enable react-hooks/set-state-in-effect */
    fetchJson<T>(url)
      .then((d) => live && setState(d === null ? { status: "missing" } : { status: "ready", data: d }))
      .catch(() => live && setState({ status: "error" }));
    return () => { live = false; };
  }, [url]);
  return state;
}
