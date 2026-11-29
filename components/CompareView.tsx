"use client";
import Link from "next/link";
import { clearCompare, toggleCompare, useCompare } from "@/lib/compare-store";
import styles from "./CompareView.module.css";

export interface CompareProduct {
  id: string; category: string; categoryLabel: string; brand: string; model: string; points: number; image: string | null;
  riders: { slug: string; name: string; team: string | null }[]; link: string | null;
}

export default function CompareView({ products }: { products: CompareProduct[] }) {
  const ids = useCompare();
  const chosen = ids.map((id) => products.find((p) => p.id === id)).filter((p): p is CompareProduct => !!p);

  if (chosen.length === 0) {
    return (
      <div className={styles.empty}>
        <p>No products selected yet. Open an equipment category and select between two and four products marked “Compare”.</p>
        <Link href="/equipment" className="btn btn-solid">Browse equipment</Link>
      </div>
    );
  }
  return (
    <div>
      <button className={styles.clear} onClick={clearCompare}>Clear all</button>
      <div className={styles.scroll}>
        <table className={styles.table}>
          <thead>
            <tr><th />{chosen.map((p) => (
              <th key={p.id}>
                {p.image && /* eslint-disable-next-line @next/next/no-img-element */ <img src={p.image} alt="" width={120} height={120} />}
                <strong>{p.brand} {p.model}</strong>
                <button onClick={() => toggleCompare(p.id)} aria-label={`Remove ${p.brand} ${p.model}`}>Remove</button>
              </th>
            ))}</tr>
          </thead>
          <tbody>
            <tr><th scope="row">Category</th>{chosen.map((p) => <td key={p.id}>{p.categoryLabel}</td>)}</tr>
            <tr><th scope="row">Riders</th>{chosen.map((p) => <td key={p.id}>{p.riders.length}</td>)}</tr>
            <tr><th scope="row">Points</th>{chosen.map((p) => <td key={p.id}>{p.points}</td>)}</tr>
            <tr><th scope="row">Used by</th>{chosen.map((p) => <td key={p.id}>{p.riders.slice(0, 6).map((r) => <a key={r.slug} href={`/riders/${r.slug}`}>{r.name}</a>)}{p.riders.length > 6 && <small>+{p.riders.length - 6} more</small>}</td>)}</tr>
            <tr><th scope="row">Shop</th>{chosen.map((p) => <td key={p.id}>{p.link ? <a className="btn btn-solid" href={p.link} target="_blank" rel="sponsored noopener">Shop</a> : "—"}</td>)}</tr>
          </tbody>
        </table>
      </div>
      <p className="eyebrow" style={{ marginTop: 16 }}>Points measure visibility in the tracked field, not product quality.</p>
    </div>
  );
}
