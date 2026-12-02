"use client";
import { useEffect, useRef, useState } from "react";
import { scrollToId, useScrollSpy } from "@/lib/scroll-spy";
export interface NavEntry { label: string; id: string }

/** Réglages du verre liquide : plus transparent et plus de volume (bord lumineux, reflet, réfraction) que l'original. */
const GLASS_CONFIG = {
  blurAmount: 0.22, refraction: 0.78, chromAberration: 0.02, edgeHighlight: 0.38, specular: 0.55, fresnel: 1.25,
  distortion: 0.035, cornerRadius: 34, zRadius: 36, saturation: 0.14, tintStrength: 0, brightness: 0.02,
  shadowOpacity: 0.34, shadowSpread: 16, shadowOffsetY: 8, button: true,
};

type GlassInstance = { destroy: () => void };

/**
 * Menu flottant en bas de page (≤ 1024 px, le CSS d'origine l'affiche seulement sur mobile et tablette).
 * Le style « verre » fonctionne en CSS pur (flou et saturation) ; le rendu WebGL « liquid glass » (/vendor/liquidglass)
 * est chargé en plus, uniquement sur mobile, sans réduction de transparence ni économie de données.
 */
export default function RiderGlassMenu({ entries }: { entries: NavEntry[] }) {
  const nav = useRef<HTMLElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  const [edges, setEdges] = useState({ left: false, right: false });
  const active = useScrollSpy(entries.map((e) => e.id));

  // garde le lien actif visible dans la piste horizontale
  useEffect(() => {
    const t = track.current;
    const link = t?.querySelector<HTMLElement>('a[aria-current="location"]');
    if (t && link && t.scrollWidth > t.clientWidth) t.scrollTo({ left: Math.max(0, link.offsetLeft - (t.clientWidth - link.offsetWidth) / 2), behavior: "smooth" });
  }, [active]);

  useEffect(() => {
    const t = track.current;
    if (!t) return;
    const update = () => { const max = t.scrollWidth - t.clientWidth; setEdges({ left: t.scrollLeft > 2, right: max > 2 && t.scrollLeft < max - 2 }); };
    update();
    t.addEventListener("scroll", update, { passive: true });
    addEventListener("resize", update);
    return () => { t.removeEventListener("scroll", update); removeEventListener("resize", update); };
  }, [entries.length]);

  useEffect(() => {
    const el = nav.current;
    const conn = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
    if (!el || !matchMedia("(max-width: 1024px)").matches || matchMedia("(prefers-reduced-transparency: reduce)").matches || conn?.saveData || !("WebGLRenderingContext" in window)) return;
    let instance: GlassInstance | undefined;
    let cancelled = false;
    el.dataset.config = JSON.stringify(GLASS_CONFIG);
    (document.fonts?.ready ?? Promise.resolve())
      .then(() => import(/* webpackIgnore: true */ /* @vite-ignore */ "/vendor/liquidglass/index.js" as string))
      .then((m: { LiquidGlass: { init: (o: { root: Element; glassElements: Element[] }) => Promise<GlassInstance> } }) =>
        m.LiquidGlass.init({ root: document.getElementById("main-content") ?? document.body, glassElements: [el] }))
      .then((i) => { if (cancelled) { i.destroy(); return; } instance = i; setReady(true); })
      .catch(() => setReady(false)); // repli : le verre CSS reste en place
    return () => { cancelled = true; instance?.destroy(); setReady(false); };
  }, []);

  if (entries.length < 2) return null;
  const cls = ["rider-glass-menu", ready && "is-liquidglass-ready", edges.left && "has-more-left", edges.right && "has-more-right"].filter(Boolean).join(" ");
  return (
    <nav ref={nav} className={cls} aria-label="Rider page sections">
      <div className="rider-glass-menu-track" ref={track}>
        {entries.map((e) => (
          <a key={e.id} href={`#${e.id}`} className={active === e.id ? "is-active" : undefined} aria-current={active === e.id ? "location" : undefined}
             onClick={(ev) => { ev.preventDefault(); scrollToId(e.id); }}>{e.label}</a>
        ))}
      </div>
    </nav>
  );
}
