import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { getCategories, getCategory } from "@/lib/domain/equipment";
import ZoomImage from "@/components/ZoomImage";
import CompareButton from "@/components/CompareButton";
import styles from "../equipment.module.css";

export const dynamicParams = false;
// L'export statique exige au moins une valeur : sans données d'équipement, une valeur de repli renvoie un 404.
export const generateStaticParams = () => { const cats = getCategories(); return cats.length ? cats.map((c) => ({ cat: c.slug })) : [{ cat: "none" }]; };

export async function generateMetadata({ params }: PageProps<"/equipment/[cat]">): Promise<Metadata> {
  const { cat } = await params;
  const c = getCategory(cat);
  return c ? { title: `${c.plural} used by pro riders`, description: `${c.products.length} ${c.plural.toLowerCase()} used by ${c.riderCount} tracked riders, ranked by representation and competition points.`, alternates: { canonical: `/equipment/${c.slug}` } } : {};
}

export default async function CategoryPage({ params }: PageProps<"/equipment/[cat]">) {
  const { cat } = await params;
  const c = getCategory(cat);
  if (!c) notFound();
  return (
    <div className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow"><Link href="/equipment">Equipment</Link> · {c.group}</p>
      <h1 className="h1" style={{ margin: "8px 0 8px" }}>{c.plural}</h1>
      <p className="eyebrow" style={{ marginBottom: 24 }}>{c.products.length} products · {c.riderCount} riders</p>
      <ol className={styles.list}>
        {c.products.map((p, i) => (
          <li key={p.id} className={styles.item}>
            <span className={styles.pos}>{String(i + 1).padStart(2, "0")}</span>
            <div className={styles.thumb}>{p.image ? <ZoomImage image={p.image} alt={`${p.brand} ${p.model}`} sizes="72px" /> : <span className={styles.nophoto} aria-hidden="true">No photo</span>}</div>
            <div className={styles.meta}>
              <strong>{p.brand} {p.model}</strong>
              <small>{p.riders.length} riders · {p.points} competition points</small>
              <div className={styles.riders}>{p.riders.slice(0, 5).map((r) => <a key={r.slug} href={`/riders/${r.slug}`}>{r.display_name}</a>)}{p.riders.length > 5 && <span>+{p.riders.length - 5}</span>}</div>
            </div>
            <div className={styles.actions}>
              <CompareButton id={p.id} />
              {p.link && <a className="btn btn-solid" href={p.link} target="_blank" rel="sponsored noopener">Shop</a>}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
