import PromoCards, { type PromoCard } from "./PromoCards";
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

/**
 * Bloc de 3 cartes au-dessus du pied de page, sur toutes les pages (promo-strip de la prod).
 * Rendu statique : vainqueurs femmes / hommes de la dernière course et leur matériel commun.
 * Côté navigateur, PromoCards propose ensuite des riders au hasard de la même discipline que la page.
 */
export default function PromoStrip() {
  const w = winnerOf("women"), m = winnerOf("men");
  if (!w || !m) return null;
  const common = commonEquipment(w.rider, m.rider);
  const rider = (role: "women" | "men", x: NonNullable<typeof w>): PromoCard => ({
    role, label: `Top 1 ${role === "women" ? "Women" : "Men"} · Last race`, title: x.rider.display_name, note: x.event,
    href: `/riders/${x.rider.slug}`, link: "View winner", image: x.rider.photo ?? null,
    initials: x.rider.display_name.split(/\s+/).map((p) => p[0]).join("").slice(0, 2),
  });
  const img = common && imageSet(`/img/equipment/${slugify(common.cat)}-${slugify(common.br)}-${slugify(common.m)}.webp`, 600, 600, true);
  const equipment: PromoCard | null = common ? {
    role: "equipment", label: `Common equipment · ${prettifyCategory(common.cat)}`, title: `${common.br} ${common.m}`,
    note: "Used by both last-race winners.", href: `/equipment/${categorySlug(common.cat)}`, link: "Explore category", image: img || null, initials: "+",
  } : null;
  return <PromoCards initial={[rider("women", w), ...(equipment ? [equipment] : []), rider("men", m)]} />;
}
