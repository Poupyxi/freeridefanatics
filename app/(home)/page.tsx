import Hero from "@/components/home/Hero";
import Explore from "@/components/home/Explore";
import Rankings from "@/components/home/Rankings";
import BestEquipment from "@/components/home/BestEquipment";
import Faq from "@/components/home/Faq";
import CtaDark from "@/components/home/CtaDark";
import { getRiders } from "@/lib/data/riders";
import { getCompetitions } from "@/lib/domain/competitions";
import { carouselCategories } from "@/lib/domain/equipment";
import { standingsView } from "@/lib/view/standings";

export default function Home() {
  const riders = getRiders();
  const comp = getCompetitions()[0];
  const categories = carouselCategories();
  const jsonLd = [
    { "@context": "https://schema.org", "@type": "WebSite", name: "RidersFanatics", alternateName: ["Riders Fanatics", "Rider Fanatic", "RiderFanatic"], url: "/" },
  ];
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <Hero riderCount={riders.length} slugs={riders.map((r) => r.slug)} />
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
