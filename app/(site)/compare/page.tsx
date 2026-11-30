import type { Metadata } from "next";
import Link from "next/link";
import CompareView from "@/components/CompareView";
import BodyClass from "@/components/BodyClass";

export const metadata: Metadata = {
  title: { absolute: "Compare Professional Downhill Equipment | RidersFanatics" },
  description: "Compare up to four professional downhill products by tracked riders, teams, podiums and competition points on RidersFanatics.",
  alternates: { canonical: "/compare" },
};

/** Comparateur de la prod (build_compare_page), sans l'encadré « How to read » ni le guide. */
export default function ComparePage() {
  return (
    <>
      <BodyClass name="compare-page" />
      <section className="hero compare-hero"><div className="wrap hero-inner">
        <div className="label">Simple comparison · Up to 4 products</div>
        <h1>Compare race equipment.</h1>
        <p className="sub">Place products from the same category side by side using verified RidersFanatics data: tracked riders, teams, podiums and points in the current competition.</p>
      </div></section>
      <div className="wrap"><nav className="breadcrumbs" aria-label="Breadcrumb"><Link href="/">Home</Link><span aria-hidden="true">/</span><Link href="/equipment">Equipment</Link><span aria-hidden="true">/</span><span aria-current="page">Compare</span></nav></div>
      <section className="section"><div className="wrap">
        <div data-compare-page aria-live="polite"><CompareView /></div>
      </div></section>
    </>
  );
}
