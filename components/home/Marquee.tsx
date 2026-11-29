"use client";
import { Children, useEffect, useRef, type ReactNode } from "react";

/** Défilement continu lent, pause au survol, glisser pour parcourir (port de data-marquee). */
export default function Marquee({ children }: { children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = root.current, tr = track.current;
    if (!el || !tr) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const SPEED = 28;
    let x = 0, half = 0, paused = false, dragging = false, last: number | null = null, startX = 0, startTrack = 0, moved = 0, raf = 0;
    const measure = () => { half = tr.scrollWidth / 2; };
    measure();
    const tick = (now: number) => {
      if (last === null) last = now;
      const dt = Math.min((now - last) / 1000, 0.1); last = now;
      if (!paused && !dragging && !reduced) x -= SPEED * dt;
      if (half > 0) { while (x <= -half) x += half; while (x > 0) x -= half; }
      tr.style.transform = `translateX(${x}px)`;
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    const enter = () => { paused = true; }, leave = () => { paused = false; };
    const move = (e: PointerEvent) => { if (!dragging) return; const d = e.clientX - startX; moved = Math.max(moved, Math.abs(d)); x = startTrack + d; };
    const up = () => { dragging = false; removeEventListener("pointermove", move); removeEventListener("pointerup", up); };
    const down = (e: PointerEvent) => { dragging = true; startX = e.clientX; startTrack = x; moved = 0; addEventListener("pointermove", move); addEventListener("pointerup", up); };
    const click = (e: MouseEvent) => { if (moved > 8) { e.preventDefault(); e.stopPropagation(); moved = 0; } };
    el.addEventListener("mouseenter", enter); el.addEventListener("mouseleave", leave);
    tr.addEventListener("pointerdown", down); tr.addEventListener("click", click, true);
    addEventListener("resize", measure);
    return () => { cancelAnimationFrame(raf); removeEventListener("resize", measure); removeEventListener("pointermove", move); removeEventListener("pointerup", up); el.removeEventListener("mouseenter", enter); el.removeEventListener("mouseleave", leave); tr.removeEventListener("pointerdown", down); tr.removeEventListener("click", click, true); };
  }, []);

  // Deux copies pour une boucle sans couture ; la seconde est masquée aux lecteurs d'écran.
  return (
    <div className="carousel" ref={root} aria-label="Best equipment by category">
      <div className="carousel-track" ref={track}>
        {children}
        <div style={{ display: "contents" }} aria-hidden="true">{Children.map(children, (c) => c)}</div>
      </div>
    </div>
  );
}
