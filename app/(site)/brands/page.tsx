import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";

type StaticPage = { title: string; description: string; html: string };

/** Page Brands de la prod (build_brands_directory), exportée par pipeline/scripts/export_competition_pages.py. */
function brandsPage(): StaticPage | null {
  const file = path.join(process.cwd(), "data/notion/static-pages/brands.json");
  try { return JSON.parse(fs.readFileSync(file, "utf8")) as StaticPage; } catch { return null; }
}

export function generateMetadata(): Metadata {
  const page = brandsPage();
  return {
    title: { absolute: page?.title || "Mountain Bike Brands Used by Pro Riders | RidersFanatics" },
    description: page?.description || "Mountain bike brands used by the professional riders tracked by RidersFanatics.",
    alternates: { canonical: "/brands" },
  };
}

export default function Page() {
  const page = brandsPage();
  if (!page?.html) {
    return (
      <section className="section brand-directory-intro">
        <div className="wrap">
          <div className="label">Verified race equipment directory</div>
          <h1>Mountain bike brands used by professional riders</h1>
          <p>The brand directory is published with the next data update. Meanwhile, browse the <Link href="/equipment">equipment database</Link>.</p>
        </div>
      </section>
    );
  }
  return <div className="brands-page" dangerouslySetInnerHTML={{ __html: page.html }} />;
}
