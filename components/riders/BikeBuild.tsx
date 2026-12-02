"use client";
import { useEffect, useRef, useState } from "react";
import Picture from "../Picture";
import type { BannerPart } from "@/lib/data/rider-view";

const LABEL = { shock: "Rear shock", frame: "Frame", fork: "Fork" } as const;
const SEQUENCE_MS = 5800; // durée de l'animation du cadre (CSS d'origine)

/**
 * Bannière « Race Setup ». Le cadre s'anime : le contour se dessine, devient un croquis au crayon, puis se résout en photo.
 * L'animation attend d'être visible à 35 % pour que personne ne la rate, et peut être rejouée (port de frame-reveal).
 */
export default function BikeBuild({ parts }: { parts: BannerPart[] }) {
  const reveal = parts.find((p) => p.slot === "frame")?.reveal;
  const node = useRef<HTMLSpanElement>(null);
  const [armed, setArmed] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [done, setDone] = useState(false);
  const [runs, setRuns] = useState(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const play = () => {
    if (timer.current) clearTimeout(timer.current);
    setDone(false);
    setPlaying(false);
    // Un court délai entre le retrait et le rajout de la classe relance les animations CSS ;
    // recharger le SVG (?r=N) relance aussi son propre tracé.
    timer.current = setTimeout(() => {
      setRuns((n) => n + 1);
      setPlaying(true);
      timer.current = setTimeout(() => setDone(true), SEQUENCE_MS);
    }, 60);
  };

  useEffect(() => {
    const el = node.current;
    if (!reveal || !el || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- armer l'animation seulement côté client, sans mouvement réduit
    setArmed(true);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sans IntersectionObserver, on joue tout de suite
    if (!("IntersectionObserver" in window)) { play(); return; }
    const io = new IntersectionObserver((entries) => { if (entries.some((e) => e.isIntersecting)) { io.disconnect(); play(); } }, { threshold: 0.35 });
    io.observe(el);
    return () => { io.disconnect(); if (timer.current) clearTimeout(timer.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- play() est stable pour cette instance
  }, [reveal?.draw]);

  return (
    <div className={`bike-build${done ? " reveal-done" : ""}`} id="race-setup">
      <div className="bb-label">Race Setup</div>
      <div className="bb-stage">
        {parts.map((b) => {
          const photo = <Picture image={b.image} alt={b.title} sizes="(max-width: 700px) 60vw, 400px" className="bb-photo" />;
          const visual = b.slot === "frame" && b.reveal ? (
            <span ref={node} className={`bb-reveal${armed ? " armed" : ""}${playing ? " playing" : ""}`} data-frame-reveal>
              {photo}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="bb-sketch" src={b.reveal.sketch} alt="" aria-hidden="true" loading="lazy" width={600} height={450} />
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="bb-draw" src={runs ? `${b.reveal.draw}?r=${runs}` : b.reveal.draw} alt="" aria-hidden="true" loading="lazy" width={600} height={450} />
            </span>
          ) : photo;
          const inner = (<>{visual}<figcaption><span className="bb-cat">{LABEL[b.slot]}</span> <span className="bb-name">{b.title}</span></figcaption></>);
          return (
            <figure key={b.slot} id={`equipment-${b.slot}`} className={`bb-part bb-${b.slot}`}>
              {b.href ? <a href={b.href} target="_blank" rel="noopener">{inner}</a> : inner}
            </figure>
          );
        })}
      </div>
      {reveal && armed && <button type="button" className="bb-replay" onClick={(e) => { e.preventDefault(); play(); }}>↻ Replay</button>}
    </div>
  );
}
