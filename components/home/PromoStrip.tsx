import Link from "next/link";
import Picture from "@/components/Picture";
import { getCompetitions, getRoundResults, getRounds } from "@/lib/domain/competitions";
import { canonicalProduct, categorySlug, prettifyCategory } from "@/lib/domain/equipment";
import { imageSet } from "@/lib/images";
import { normText, slugify } from "@/lib/domain/text";
import type { Rider } from "@/lib/data/types";

function winnerOf(gender: "men" | "women") {
  const c = getCompetitions()[0];
  if (!c) return null;
  const rounds = getRounds(c);
  const last = [...rounds].reverse().find((r) => getRoundResults(c, r, gender).some((x) => x.row.place === 1));
  const win = last && getRoundResults(c, last, gender).find((x) => x.row.place === 1);
  return win && last ? { rider: win.rider, event: last.event } : null;
}

/** Première pièce de matériel identique chez les deux vainqueurs (comme promo-strip d'origine). */
function commonEquipment(a: Rider, b: Rider) {
  const key = (e: Rider["equipment"][number]) => {
    const model = (e.model_detail ?? "").split(";")[0].trim();
    if (!model || !e.brand) return null;
    const [br, m] = canonicalProduct(e.category, e.brand, model);
    return { id: `${e.category}|${normText(br)}|${normText(m)}`, cat: e.category, br, m };
  };
  const bs = new Map(b.equipment.map((e) => [key(e)?.id, e]));
  for (const e of a.equipment) { const k = key(e); if (k && bs.has(k.id)) return k; }
  return null;
}

export default function PromoStrip() {
  const w = winnerOf("women"), m = winnerOf("men");
  if (!w || !m) return null;
  const common = commonEquipment(w.rider, m.rider);
  const card = (role: string, x: NonNullable<typeof w>) => (
    <article className="promo-card" key={role}>
      <div className="promo-card-media">{x.rider.photo ? <Picture image={x.rider.photo} alt="" /> : <span className="initials" aria-hidden="true">{x.rider.display_name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2)}</span>}</div>
      <div className="promo-card-copy"><span className="direct-ad-disclosure">Top 1 {role} · Last race</span><strong>{x.rider.display_name}</strong><p>{x.event}</p></div>
      <a className="promo-card-link" href={`/riders/${x.rider.slug}`}>View winner <span aria-hidden="true">→</span></a>
    </article>
  );
  const img = common && imageSet(`/img/equipment/${slugify(common.cat)}-${slugify(common.br)}-${slugify(common.m)}.webp`, 600, 600, true);
  return (
    <div data-season-scope="summer"><aside className="direct-ad promo-strip" aria-label="Latest winners and equipment">
      <div className="wrap">
        <div className="promo-grid">
          {card("Women", w)}
          {common && (
            <article className="promo-card">
              <div className="promo-card-media">{img && <Picture image={img} alt="" />}</div>
              <div className="promo-card-copy"><span className="direct-ad-disclosure">Common equipment · {prettifyCategory(common.cat)}</span><strong>{common.br} {common.m}</strong><p>Used by both last-race winners.</p></div>
              <Link className="promo-card-link" href={`/equipment/${categorySlug(common.cat)}`}>Explore category <span aria-hidden="true">→</span></Link>
            </article>
          )}
          {card("Men", m)}
        </div>
      </div>
    </aside></div>
  );
}
