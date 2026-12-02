"use client";
import { useState } from "react";
import styles from "./FavoritesGrid.module.css";

interface Item { category: string; search: string; badge: string | null; image: string; alt: string; type: string; name: string; description: string }
const FILTERS = [["all", "All"], ["cockpit", "Cockpit"], ["components", "Components"], ["wheels", "Wheels & tires"]] as const;

export default function FavoritesGrid({ items }: { items: Item[] }) {
  const [filter, setFilter] = useState("all");
  const [q, setQ] = useState("");
  const list = items.filter((i) => (filter === "all" || i.category === filter) && (!q.trim() || i.search.toLowerCase().includes(q.trim().toLowerCase())));
  return (
    <>
      <div className={styles.bar}>
        <div role="group" aria-label="Filter by category" className={styles.chips}>
          {FILTERS.map(([id, label]) => <button key={id} aria-pressed={filter === id} onClick={() => setFilter(id)}>{label}</button>)}
        </div>
        <input type="search" aria-label="Search products" placeholder="Search the selection" value={q} onChange={(e) => setQ(e.target.value)} />
        <span className="eyebrow" aria-live="polite"><strong>{list.length}</strong> products</span>
      </div>
      <ul className={styles.grid}>
        {list.map((i) => (
          <li key={i.name} className={styles.card}>
            <div className={styles.media}>{i.badge && <span className={styles.badge}>{i.badge}</span>}{/* eslint-disable-next-line @next/next/no-img-element */}<img src={i.image} alt={i.alt} loading="lazy" width={300} height={300} /></div>
            <div className={styles.copy}><span className="eyebrow">{i.type}</span><h3 translate="no">{i.name}</h3><p>{i.description}</p><button disabled>Link needed</button></div>
          </li>
        ))}
      </ul>
      {list.length === 0 && <p className={styles.empty}>No product matches this selection.</p>}
    </>
  );
}
