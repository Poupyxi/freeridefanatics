import Link from "next/link";
import type { Metadata } from "next";
import { GROUP_CONTENT, GROUP_ORDER, getCategories } from "@/lib/domain/equipment";
import Picture from "@/components/Picture";
import EquipmentProdPage from "@/components/equipment/EquipmentProdPage";
import { staticPage } from "@/lib/data/static-pages";
import styles from "./equipment.module.css";

/** Annuaire Equipment de la prod (build_equipment_directory) ; la version React sert de repli sans export. */
export function generateMetadata(): Metadata {
  const page = staticPage("equipment");
  return {
    title: page?.title ? { absolute: page.title } : "Equipment",
    description: page?.description || "Race equipment of professional riders, by category: most represented products and the riders using them.",
    alternates: { canonical: "/equipment" },
  };
}

export default function EquipmentPage() {
  const page = staticPage("equipment");
  if (page) {
    const winter = staticPage("equipment-winter");
    return <EquipmentProdPage html={page.html} winterHtml={winter?.html ?? null} metas={winter ? { summer: { title: page.title, description: page.description }, winter: { title: winter.title, description: winter.description } } : undefined} />;
  }
  const cats = getCategories();
  const productCount = cats.reduce((s, c) => s + c.products.length, 0);
  return (
    <div className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow">Professional race equipment · Verified setups</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }}>Race equipment, decoded.</h1>
      <p style={{ color: "var(--muted)", maxWidth: 560, marginBottom: 24 }}>Every category connects products to riders, teams and results within the selected competition.</p>
      <p className="eyebrow">{cats.length} categories · {productCount} products</p>
      <p style={{ margin: "16px 0 32px" }}><Link href="/compare" className="btn btn-solid">Open comparator</Link></p>
      {GROUP_ORDER.map((g) => {
        const list = cats.filter((c) => c.group === g);
        if (!list.length) return null;
        const [title, desc] = GROUP_CONTENT[g];
        return (
          <section key={g} className={styles.group}>
            <h2 className="h2">{title}</h2>
            <p className={styles.desc}>{desc}</p>
            <ul className={styles.grid}>
              {list.map((c) => {
                const top = c.products[0];
                return (
                  <li key={c.slug}>
                    <Link href={`/equipment/${c.slug}`} className={styles.card}>
                      <div className={styles.thumb}>{top?.image && <Picture image={top.image} alt="" />}</div>
                      <div>
                        <span className="eyebrow">{c.products.length} products · {c.riderCount} riders</span>
                        <h3>{c.plural}</h3>
                        {top && <p>{top.brand} {top.model}</p>}
                      </div>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
