"use client";
import { useEffect, useState } from "react";

const KEY = "rf-preprod-home-appearance-v1";
const EVENT = "rf-season-change";
export type Season = "summer" | "winter";

/** Saison choisie avec la bascule du header (mémorisée entre les pages), pour les listes qui en dépendent. */
export function useSeason(): Season {
  const [season, setSeason] = useState<Season>("summer");
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- lecture du choix mémorisé, uniquement côté client
    try { if (localStorage.getItem(KEY) === "winter") setSeason("winter"); } catch { /* ignoré */ }
    const onChange = (e: Event) => setSeason((e as CustomEvent<Season>).detail);
    window.addEventListener(EVENT, onChange);
    return () => window.removeEventListener(EVENT, onChange);
  }, []);
  return season;
}

/** Bascule été/hiver de la page d'accueil (port de seasonal-home.js) : classes + blocs [data-season-scope]. */
export default function SeasonSwitch() {
  const [winter, setWinter] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- lecture du choix mémorisé, uniquement côté client
    try { if (localStorage.getItem(KEY) === "winter") setWinter(true); } catch { /* ignoré */ }
  }, []);

  useEffect(() => {
    // Accueil (toute la page), header et pied de page portent .seasonal-home.
    document.querySelectorAll(".seasonal-home").forEach((root) => root.classList.toggle("season-winter", winter));
    document.body.classList.toggle("season-winter", winter);
    document.querySelectorAll<HTMLElement>("[data-season-scope]").forEach((el) => { el.hidden = el.dataset.seasonScope !== (winter ? "winter" : "summer"); });
    const status = document.getElementById("season-appearance-status");
    if (status) status.textContent = winter ? "Winter" : "Summer";
    try { localStorage.setItem(KEY, winter ? "winter" : "summer"); } catch { /* ignoré */ }
    window.dispatchEvent(new CustomEvent(EVENT, { detail: winter ? "winter" : "summer" }));
    return () => { document.body.classList.remove("season-winter"); };
  }, [winter]);

  return (
    <button className="season-switch" type="button" role="switch" aria-label="Winter appearance" aria-checked={winter} aria-describedby="season-appearance-status" onClick={() => setWinter((w) => !w)} />
  );
}
