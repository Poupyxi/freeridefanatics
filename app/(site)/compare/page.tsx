import type { Metadata } from "next";
import { getCategories } from "@/lib/domain/equipment";
import CompareView, { type CompareProduct } from "@/components/CompareView";

export const metadata: Metadata = { title: "Compare equipment", description: "Compare up to four products side by side using tracked riders, teams and competition points.", alternates: { canonical: "/compare" } };

export default function ComparePage() {
  const products: CompareProduct[] = getCategories().flatMap((c) =>
    c.products.map((p) => ({
      id: p.id, category: c.category, categoryLabel: c.plural, brand: p.brand, model: p.model, points: p.points,
      image: p.image?.src ?? null, link: p.link,
      riders: p.riders.map((r) => ({ slug: r.slug, name: r.display_name, team: r.team })),
    })),
  );
  return (
    <div className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow">Simple comparison · Up to 4 products</p>
      <h1 className="h1" style={{ margin: "8px 0 24px" }}>Compare race equipment</h1>
      <CompareView products={products} />
    </div>
  );
}
