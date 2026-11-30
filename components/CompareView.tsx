"use client";
import { clearCompare, removeCompare, useCompare, type CompareItem } from "@/lib/compare-store";

/** Comparateur (renderPage du site.js de la prod) : une carte par produit, avec riders, podiums et variantes. */
export default function CompareView() {
  const chosen = useCompare();

  if (chosen.length === 0) {
    return (
      <div className="compare-empty">
        <h2>No products selected yet.</h2>
        <p>Open an equipment category and select between two and four products marked “Compare”.</p>
        <a className="btn btn-solid" href="/equipment">Browse equipment</a>
      </div>
    );
  }
  const first = chosen[0];
  return (
    <>
      <div className="compare-page-head">
        <div>
          <div className="label">{first.competition || "Current competition"}</div>
          <h2>{first.categoryLabel || first.category} comparison</h2>
        </div>
        <button type="button" className="compare-clear" onClick={clearCompare}>Clear comparison</button>
      </div>
      {chosen.length < 2 && <p className="compare-hint">Select at least one more product from the same category to complete the comparison.</p>}
      <div className="compare-grid">
        {chosen.map((p) => <Card key={p.id} p={p} />)}
      </div>
    </>
  );
}

function Card({ p }: { p: CompareItem }) {
  const riders = (p.riders || []).filter((r) => typeof r?.url === "string" && r.url.startsWith("/riders/"));
  return (
    <article className="compare-card">
      <button type="button" className="compare-remove" aria-label={`Remove ${p.title} from comparison`} onClick={() => removeCompare(p.id)}>Remove</button>
      {p.image && p.image.startsWith("/img/equipment/")
        // eslint-disable-next-line @next/next/no-img-element
        ? <img src={p.image} alt={p.title} loading="lazy" />
        : <div className="compare-placeholder">RF</div>}
      <div className="label">{p.brand || p.categoryLabel}</div>
      <h3>{p.title}</h3>
      <Fact label="Tracked riders" value={String(p.riderCount || 0)} />
      <Fact label="Podiums" value={String(p.podiums ?? 0)} />
      <Fact label="Wins" value={String(p.wins ?? 0)} />
      <Fact label="Competition points" value={String(p.points || 0)} />
      {p.variants && p.variants.length > 0 && <Fact label="Versions used" value={p.variants.join(", ")} />}
      <Fact label="Teams" value={(p.teams || []).join(", ") || "—"} />
      <div className="compare-riders">
        <span>Riders</span>
        <div>{riders.length ? riders.map((r) => <a key={r.url} href={r.url}>{r.name || "Rider"}</a>) : <em>No rider linked</em>}</div>
      </div>
      {p.productUrl && /^https?:\/\//.test(p.productUrl) && <a className="shop-btn compare-source" href={p.productUrl} target="_blank" rel="noopener sponsored">Product details</a>}
    </article>
  );
}

const Fact = ({ label, value }: { label: string; value: string }) => (
  <div className="compare-fact"><span>{label}</span><strong>{value}</strong></div>
);
