"use client";
import { useEffect, useState } from "react";

const KEY = "rf-preprod-home-appearance-v1";

/** Bascule été/hiver de la page d'accueil (port de seasonal-home.js) : classes + blocs [data-season-scope]. */
export default function SeasonSwitch() {
  const [winter, setWinter] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- lecture du choix mémorisé, uniquement côté client
    try { if (localStorage.getItem(KEY) === "winter") setWinter(true); } catch { /* ignoré */ }
  }, []);

  useEffect(() => {
    const root = document.querySelector(".seasonal-home");
    root?.classList.toggle("season-winter", winter);
    document.body.classList.toggle("season-winter", winter);
    document.querySelectorAll<HTMLElement>("[data-season-scope]").forEach((el) => { el.hidden = el.dataset.seasonScope !== (winter ? "winter" : "summer"); });
    const status = document.getElementById("season-appearance-status");
    if (status) status.textContent = winter ? "Winter" : "Summer";
    try { localStorage.setItem(KEY, winter ? "winter" : "summer"); } catch { /* ignoré */ }
    return () => { document.body.classList.remove("season-winter"); };
  }, [winter]);

  return (
    <button className="season-switch" type="button" role="switch" aria-label="Winter appearance" aria-checked={winter} aria-describedby="season-appearance-status" onClick={() => setWinter((w) => !w)} />
  );
}
