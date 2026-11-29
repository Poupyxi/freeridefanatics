import pages from "@/data/pages.json";
import styles from "./LegalPage.module.css";

export type LegalKey = keyof typeof pages;
export const legalMeta = (k: LegalKey) => ({ title: pages[k].title, description: pages[k].description, alternates: { canonical: `/${k}` } });

export default function LegalPage({ slug }: { slug: LegalKey }) {
  const p = pages[slug];
  return (
    <article className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow">{p.label}</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }} dangerouslySetInnerHTML={{ __html: p.title }} />
      <p className={styles.lead} dangerouslySetInnerHTML={{ __html: p.lead }} />
      <p className="eyebrow">{p.updated}</p>
      <div className={styles.body} dangerouslySetInnerHTML={{ __html: p.html }} />
    </article>
  );
}
