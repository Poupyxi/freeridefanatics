import type { Metadata } from "next";
import Link from "next/link";
import { staticPage } from "@/lib/data/static-pages";

/** Page Brands de la prod (build_brands_directory). */
const brandsPage = () => staticPage("brands");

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
