import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import guides from "@/data/guides.json";
import { SITE_URL } from "@/lib/site";
import styles from "./guide.module.css";

type Lang = keyof typeof guides.langs;
const hreflang = (l: string) => (guides.hreflang as Record<string, string>)[l] ?? l;

export const dynamicParams = false;
export const generateStaticParams = () => guides.order.map((lang) => ({ lang }));

export async function generateMetadata({ params }: PageProps<"/guides/[lang]">): Promise<Metadata> {
  const { lang } = await params;
  const g = guides.langs[lang as Lang];
  if (!g) return {};
  return {
    title: (guides.seoTitles as Record<string, string>)[lang] ?? g.title, description: g.meta,
    alternates: {
      canonical: `/guides/${lang}`,
      languages: { ...Object.fromEntries(guides.order.map((l) => [hreflang(l), `/guides/${l}`])), "x-default": "/guides/en" },
    },
  };
}

export default async function GuidePage({ params }: PageProps<"/guides/[lang]">) {
  const { lang } = await params;
  const g = guides.langs[lang as Lang];
  if (!g) notFound();
  const ld = [
    { "@context": "https://schema.org", "@type": "Article", headline: g.title, description: g.meta, inLanguage: hreflang(lang), mainEntityOfPage: `${SITE_URL}/guides/${lang}` },
    { "@context": "https://schema.org", "@type": "FAQPage", mainEntity: g.faq.map((f) => ({ "@type": "Question", name: f.q, acceptedAnswer: { "@type": "Answer", text: f.a } })) },
  ];
  return (
    <article className="container" style={{ paddingBlock: 40 }} lang={hreflang(lang)}>
      {ld.map((o, i) => <script key={i} type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(o) }} />)}
      <p className="eyebrow">{g.label}</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }}>{g.title}</h1>
      <p className={styles.lead}>{g.lead}</p>
      <p className="eyebrow">{g.updated}</p>
      <nav className={styles.langs} aria-label={g.langlabel}>
        {guides.order.map((l) => (
          <Link key={l} href={`/guides/${l}`} hrefLang={hreflang(l)} aria-current={l === lang ? "page" : undefined}>
            {(guides.flags as Record<string, string>)[l]} {guides.langs[l as Lang].name}
          </Link>
        ))}
      </nav>
      <div className={styles.layout}>
        <div className={styles.content}>
          {g.sections.map((s, i) => (
            <section key={i} id={`s${i + 1}`}>
              <h2>{s.h}</h2>
              {s.p.map((p, j) => <p key={j}>{p}</p>)}
            </section>
          ))}
          <section>
            <h2>FAQ</h2>
            {g.faq.map((f, i) => <details key={i}><summary>{f.q}</summary><p>{f.a}</p></details>)}
          </section>
          <p className={styles.cta}><Link href="/riders" className="btn btn-solid">{g.cta1}</Link> <Link href="/standings" className="btn btn-solid">{g.cta2}</Link></p>
        </div>
        <aside className={styles.toc}>
          <strong>{g.toc}</strong>
          <ol>{g.sections.map((s, i) => <li key={i}><a href={`#s${i + 1}`}>{s.h}</a></li>)}</ol>
        </aside>
      </div>
    </article>
  );
}
