import type { Metadata } from "next";
import items from "@/data/favorites.json";
import FavoritesGrid from "@/components/FavoritesGrid";

export const metadata: Metadata = { title: "Featured products", robots: { index: false, follow: false }, alternates: { canonical: "/favorites" } };

export default function Favorites() {
  return (
    <div className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow">Current promotions</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }}>Featured products.</h1>
      <p style={{ color: "var(--muted)", maxWidth: 600, marginBottom: 24 }}>This preview shows the future promotional catalogue. Final products, campaign messages, prices and links will be added from your list. Payment, delivery and returns are handled by the marketplace seller.</p>
      <FavoritesGrid items={items} />
    </div>
  );
}
