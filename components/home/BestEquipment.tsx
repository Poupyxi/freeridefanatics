import Link from "next/link";
import Picture from "@/components/Picture";
import Marquee from "./Marquee";
import { prettifyCategory, type Category } from "@/lib/domain/equipment";

export default function BestEquipment({ categories, total }: { categories: Category[]; total: number }) {
  const slides = categories.map((c, i) => {
    const top = c.products.slice(0, 3);
    const max = Math.max(1, top[0]?.points ?? 1);
    return (
      <div className="carousel-slide" key={c.slug}>
        <div className="slide-head">
          <span className="idx">{String(i + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}</span>
          <h3><Link href={`/equipment/${c.slug}`}>{prettifyCategory(c.category)}</Link></h3>
          <span className="cat-sub">Top 3 · competition points</span>
        </div>
        <div className="podium">
          {top.map((p, r) => (
            <div key={p.id} className={`podium-item rank-${r + 1}`}>
              <span className="p-rank">{r + 1}</span>
              <span className="p-thumb">{p.image && <Picture image={p.image} alt={`${p.brand} ${p.model}`} />}</span>
              <div className="p-main">
                <h4 title={`${p.brand} ${p.model}`}>{p.brand} {p.model}</h4>
                <div className="p-bar"><span style={{ width: `${Math.max(6, Math.round((p.points / max) * 100))}%` }} /></div>
                <div className="p-foot">
                  <span className="p-meta">{p.points} pts · {p.riders.length} {p.riders.length === 1 ? "rider" : "riders"}</span>
                  {p.amazon ? <a className="p-shop" href={p.amazon} target="_blank" rel="noopener sponsored">Amazon</a> : <span className="p-shop is-muted">Tracked</span>}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  });
  return (
    <section className="section eq-carousel-section" id="equipment">
      <div className="wrap">
        <div className="section-head">
          <div><div className="label">Race-proven · Season 2026</div><h2>Best Equipment</h2></div>
          <Link className="see-all" href="/equipment">Explore all {total} categories →</Link>
        </div>
      </div>
      <Marquee>{slides}</Marquee>
    </section>
  );
}
