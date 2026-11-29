import type { Metadata } from "next";
import CompetitionsApp from "@/components/competitions/CompetitionsApp";

/**
 * Coquille unique des pages compétition (aperçu, classements, manche). L'export produit
 * /competitions/template.html ; en production competition.php la remplit à chaque requête.
 */
export const dynamicParams = false;
export const generateStaticParams = () => [{ id: "template" }];

export const metadata: Metadata = {
  title: { absolute: "__RF_TITLE__" },
  description: "__RF_DESCRIPTION__",
  alternates: { canonical: "__RF_PATH__" },
  openGraph: { type: "website", title: "__RF_TITLE__", description: "__RF_DESCRIPTION__", images: ["__RF_IMAGE__"] },
  twitter: { card: "summary_large_image", title: "__RF_TITLE__", description: "__RF_DESCRIPTION__", images: ["__RF_IMAGE__"] },
};

export default function Page() {
  return <CompetitionsApp initial="detail" />;
}
