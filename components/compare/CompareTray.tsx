"use client";
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { clearCompare, removeCompare, useCompare } from "@/lib/compare-store";

/** Message court affiché dans le panneau (catégorie redémarrée, maximum atteint). */
export const compareMessage = (text: string, count: number) => window.dispatchEvent(new CustomEvent("rf-compare-message", { detail: { text, count } }));

/**
 * Panneau flottant « ta sélection » (compare-tray de la prod) : il suit le scroll sur toutes
 * les pages dès qu'un équipement est sélectionné, liste les produits choisis et ouvre le comparateur.
 */
export default function CompareTray() {
  const items = useCompare();
  const pathname = usePathname();
  const [message, setMessage] = useState<{ text: string; count: number } | null>(null);
  useEffect(() => {
    const on = (e: Event) => setMessage((e as CustomEvent<{ text: string; count: number }>).detail);
    window.addEventListener("rf-compare-message", on);
    return () => window.removeEventListener("rf-compare-message", on);
  }, []);

  if (pathname === "/compare" || pathname === "/compare/") return null;
  const ready = items.length >= 2;
  const label = (items[0]?.categoryLabel || "products").toLowerCase();
  const status = message && message.count === items.length ? message.text
    : items.length < 2 ? "Select at least one more product." : `Ready to compare ${label}.`;
  return (
    <aside className={`compare-tray compare-tray-list${items.length ? " is-visible" : ""}`} aria-live="polite" aria-label="Your comparison selection">
      <div className="compare-tray-copy">
        <strong>{items.length} product{items.length === 1 ? "" : "s"} selected</strong>
        <span>{status}</span>
        {items.length > 0 && (
          <ul className="compare-tray-items">
            {items.map((p) => (
              <li key={p.id}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {p.image ? <img src={p.image} alt="" width={28} height={28} /> : null}
                <span>{p.title}</span>
                <button type="button" onClick={() => removeCompare(p.id)} aria-label={`Remove ${p.title}`}>×</button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="compare-tray-actions">
        <button type="button" className="compare-clear" onClick={clearCompare}>Clear</button>
        <a className={`btn btn-solid compare-open${ready ? "" : " is-disabled"}`} href="/compare" aria-disabled={!ready} onClick={(e) => { if (!ready) e.preventDefault(); }}>Compare</a>
      </div>
    </aside>
  );
}
