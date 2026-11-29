import type { Metadata } from "next";
import RoundByRound from "@/components/competitions/RoundByRound";

export const metadata: Metadata = {
  title: { absolute: "2026 UCI Downhill Results by Round | RidersFanatics" },
  description: "Round-by-round UCI MTB World Cup downhill results for 2026, with every tracked rider, finishing position and cumulative points across the season.",
  alternates: { canonical: "/standings" },
};

export default function StandingsPage() {
  return <RoundByRound />;
}
