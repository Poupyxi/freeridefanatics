import type { Metadata } from "next";
import RoundByRound from "@/components/competitions/RoundByRound";
import ProdPage from "@/components/competitions/ProdPage";
import { staticPage } from "@/lib/data/static-pages";

/** Page Standings de la prod (build_standings) ; sans export, repli sur la vue par manche. */
export function generateMetadata(): Metadata {
  const page = staticPage("standings");
  return {
    title: { absolute: page?.title || "2026 UCI Downhill Results by Round | RidersFanatics" },
    description: page?.description || "Round-by-round UCI MTB World Cup downhill results for 2026, with every tracked rider, finishing position and cumulative points across the season.",
    alternates: { canonical: "/standings" },
  };
}

export default function StandingsPage() {
  const page = staticPage("standings");
  return page ? <ProdPage html={page.html} /> : <RoundByRound />;
}
