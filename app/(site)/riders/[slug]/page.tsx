import type { Metadata } from "next";
import RidersApp from "@/components/riders/RidersApp";

/**
 * Coquille unique des fiches riders. L'export produit /riders/template.html ; en production
 * /riders/<slug> est servi par rider.php, qui remplace les jetons __RF_*__ ci-dessous par les
 * métadonnées du rider (titre, description, canonical, Open Graph, JSON-LD) et injecte ses données.
 * Un nouveau rider dans Notion n'ajoute donc aucune page : seulement /data/riders/<slug>.json.
 */
export const dynamicParams = false;
export const generateStaticParams = () => [{ slug: "template" }];

export const metadata: Metadata = {
  title: { absolute: "__RF_TITLE__" },
  description: "__RF_DESCRIPTION__",
  alternates: { canonical: "/riders/__RF_SLUG__" },
  openGraph: { type: "profile", title: "__RF_TITLE__", description: "__RF_DESCRIPTION__", images: ["__RF_IMAGE__"] },
  twitter: { card: "summary_large_image", title: "__RF_TITLE__", description: "__RF_DESCRIPTION__", images: ["__RF_IMAGE__"] },
};

export default function RiderPage() {
  return <RidersApp initial="profile" />;
}
