import type { Metadata } from "next";
import CompetitionsApp from "@/components/competitions/CompetitionsApp";

export const metadata: Metadata = { title: { absolute: "Competitions | Riders, Standings & Equipment | RidersFanatics" }, description: "Choose a competition tracked by RidersFanatics and explore its riders, standings, results and race equipment.", alternates: { canonical: "/competitions" } };

export default function Competitions() {
  return <CompetitionsApp initial="hub" />;
}
