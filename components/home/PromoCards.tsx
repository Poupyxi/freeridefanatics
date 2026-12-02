"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import Picture from "@/components/Picture";
import type { ImageSet } from "@/lib/images";
import { useSeason } from "@/components/SeasonSwitch";

export interface PromoCard {
  role: "women" | "men" | "equipment";
  label: string;
  title: string;
  note: string;
  href: string;
  link: string;
  image: ImageSet | null;
  initials: string;
}

type PoolEquipment = { key: string; category: string; name: string; photo: string | null; href: string };
type PoolRider = { slug: string; name: string; team: string; gender: "men" | "women"; disciplines: string[]; photo: string | null; equipment: PoolEquipment[] };

let poolPromise: Promise<PoolRider[]> | null = null;
const loadPool = (): Promise<PoolRider[]> => (poolPromise ??= fetch("/data/promo-pool.json")
  .then((r) => (r.ok ? (r.json() as Promise<{ riders?: PoolRider[] }>) : { riders: [] }))
  .then((d) => d.riders ?? [])
  .catch((): PoolRider[] => []));

const pick = <T,>(list: T[]): T | undefined => list[Math.floor(Math.random() * list.length)];
const initialsOf = (name: string) => { const w = name.trim().split(/\s+/); return ((w[0]?.[0] ?? "") + (w.length > 1 ? w[w.length - 1][0] : "")).toUpperCase(); };
const asImage = (src: string | null): ImageSet | null => (src ? { src, width: 180, height: 180 } : null);

/** Première visite du jour sur une page d'été : on garde les vainqueurs de la dernière course (comme la prod). */
function firstVisitToday(): boolean {
  const today = new Date().toISOString().slice(0, 10);
  try {
    if (localStorage.getItem("rf-promo-first-visit") === today) return false;
    localStorage.setItem("rf-promo-first-visit", today);
  } catch { /* stockage indisponible */ }
  return true;
}

/**
 * Cartes « femme / matériel / homme » au-dessus du pied de page.
 * Sur une fiche rider : deux riders au hasard qui partagent sa discipline (lui exclu).
 * Ailleurs : riders de la saison choisie (VTT en été, ski / snowboard en hiver).
 */
export default function PromoCards({ initial }: { initial: PromoCard[] }) {
  const [cards, setCards] = useState(initial);
  const pathname = usePathname();
  const season = useSeason();

  useEffect(() => {
    let cancelled = false;
    const slug = /^\/riders\/([^/]+)\/?$/.exec(pathname)?.[1] ?? null;
    // useSeason vaut « summer » au premier rendu : on attend la saison mémorisée avant de décider.
    let stored: string | null = null;
    try { stored = localStorage.getItem("rf-preprod-home-appearance-v1"); } catch { /* ignoré */ }
    if (stored === "winter" && season === "summer") return;
    const keepWinners = !slug && season === "summer" && firstVisitToday();
    loadPool().then((pool) => {
      if (cancelled) return;
      if (keepWinners || !pool.length) { setCards(initial); return; }
      const current = slug ? pool.find((r) => r.slug === slug) : undefined;
      const disciplines = current?.disciplines.length ? current.disciplines : season === "winter" ? ["ski", "snowboard"] : ["bike"];
      const candidates = pool.filter((r) => r.slug !== slug && r.disciplines.some((d) => disciplines.includes(d)));
      // Riders avec du matériel connu en priorité, pour que la carte du milieu ait toujours un produit.
      const draw = (gender: "men" | "women") => {
        const pool = candidates.filter((r) => r.gender === gender);
        const equipped = pool.filter((r) => r.equipment.length);
        return pick(equipped.length ? equipped : pool);
      };
      const woman = draw("women");
      const man = draw("men");
      if (!woman || !man) { setCards(initial); return; }
      const hers = new Set(woman.equipment.map((e) => e.key));
      const common = man.equipment.filter((e) => hers.has(e.key));
      const product = pick(common.length ? common : [...woman.equipment, ...man.equipment]);
      const rider = (role: "women" | "men", r: PoolRider): PromoCard => ({
        role, label: `Random ${role === "women" ? "Women" : "Men"}`, title: r.name, note: r.team,
        href: `/riders/${r.slug}`, link: "View profile", image: asImage(r.photo), initials: initialsOf(r.name),
      });
      const next: PromoCard[] = [rider("women", woman)];
      if (product) next.push({
        role: "equipment", label: `${common.length ? "Common" : "Random"} equipment · ${product.category}`, title: product.name,
        note: common.length ? "Used by both selected riders." : "Used by one of the selected riders.",
        href: product.href, link: "Explore category", image: asImage(product.photo), initials: "+",
      });
      next.push(rider("men", man));
      setCards(next);
    });
    return () => { cancelled = true; };
  }, [pathname, season, initial]);

  return (
    <aside className="direct-ad promo-strip" aria-label="Latest winners and equipment">
      <div className="wrap">
        <div className="promo-grid">
          {cards.map((c) => (
            <article className="promo-card" key={c.role} data-promo-role={c.role}>
              <div className="promo-card-media">
                {c.image ? <Picture image={c.image} alt="" sizes="72px" /> : <span className={c.role === "equipment" ? "promo-equipment-icon" : "promo-initials"} aria-hidden="true">{c.initials}</span>}
              </div>
              <div className="promo-card-copy"><span className="direct-ad-disclosure">{c.label}</span><strong>{c.title}</strong><p>{c.note}</p></div>
              {/* Fiches rider servies par rider.php : pas de préchargement Next (lien classique). */}
              {c.role === "equipment"
                ? <Link className="promo-card-link" href={c.href}>{c.link} <span aria-hidden="true">→</span></Link>
                : <a className="promo-card-link" href={c.href}>{c.link} <span aria-hidden="true">→</span></a>}
            </article>
          ))}
        </div>
      </div>
    </aside>
  );
}
