import Hero from "@/components/home/Hero";
import Explore from "@/components/home/Explore";
import Rankings from "@/components/home/Rankings";
import BestEquipment from "@/components/home/BestEquipment";
import Faq from "@/components/home/Faq";
import CtaDark from "@/components/home/CtaDark";
import { getAllRiders, getRiders } from "@/lib/data/riders";
import { hasDiscipline } from "@/lib/domain/disciplines";
import { getCompetitions } from "@/lib/domain/competitions";
import { carouselCategories } from "@/lib/domain/equipment";
import { standingsView } from "@/lib/view/standings";
import type { Metadata } from "next";

// Titre et description de la page d'accueil de la prod, repris tels quels.
export const metadata: Metadata = {
  title: { absolute: "RidersFanatics | Ski, Snowboard & Bike Downhill" },
  description: "RidersFanatics — also searched as Rider Fanatic or RiderFanatic — connects professional ski, snowboard and bike downhill riders with competitions, equipment, setups and race results.",
  alternates: { canonical: "/" },
};

export default function Home() {
  const riders = getRiders();
  // Riders ski / snowboard (hors VTT), comme les pages /winter de la prod.
  const winterRiders = getAllRiders().filter((r) => !hasDiscipline(r, "bike") && (hasDiscipline(r, "ski") || hasDiscipline(r, "snowboard")));
  const winter = {
    count: winterRiders.length,
    ski: winterRiders.filter((r) => hasDiscipline(r, "ski")).map((r) => r.slug),
    snowboard: winterRiders.filter((r) => hasDiscipline(r, "snowboard")).map((r) => r.slug),
  };
  const comp = getCompetitions()[0];
  const categories = carouselCategories();
  const jsonLd = [
    { "@context": "https://schema.org", "@type": "WebSite", name: "RidersFanatics", alternateName: ["Riders Fanatics", "Rider Fanatic", "RiderFanatic"], url: "/" },
  ];
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <Hero riderCount={getAllRiders().length} slugs={riders.map((r) => r.slug)} winter={winter} />
      <Explore />
      <div data-season-scope="summer">
        {comp && <Rankings view={standingsView(comp)} />}
        <BestEquipment categories={categories} total={categories.length} />
      </div>
      <Faq />
      <CtaDark />
    </>
  );
}
