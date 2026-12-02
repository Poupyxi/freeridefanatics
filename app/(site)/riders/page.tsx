import type { Metadata } from "next";
import RidersApp from "@/components/riders/RidersApp";

export const metadata: Metadata = {
  title: "All Riders",
  description: "Browse professional riders, bike setups, teams and season results across every competition tracked by RidersFanatics.",
  alternates: { canonical: "/riders" },
};

export default function RidersPage() {
  return <RidersApp initial="list" />;
}
