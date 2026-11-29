import "server-only";
import fs from "node:fs";
import path from "node:path";
import { IS_PREPROD } from "@/lib/site";

export interface NavGroup { title: string; href: string; items: { href: string; name: string; sub: string }[] }

/** Menu Competitions : organisations publiées de data/competitions.json (brouillons seulement en préprod). */
export function competitionMenu(): NavGroup[] {
  const file = path.join(process.cwd(), "data/competitions.json");
  const orgs = JSON.parse(fs.readFileSync(file, "utf8")).organizations ?? [];
  const ok = (s?: string) => IS_PREPROD || s === "published";
  return orgs
    .filter((o: { status?: string }) => ok(o.status))
    .map((o: { id: string; name: string; competitions: { id: string; name: string; status?: string; discipline?: string; season?: number; existing_path?: string }[] }) => ({
      title: o.name,
      href: `/competitions/${o.id}`,
      items: o.competitions.filter((c) => ok(c.status)).map((c) => ({
        href: c.existing_path ? c.existing_path.replace(/\.html$/, "") : `/competitions/${o.id}/${c.id}`,
        name: c.name,
        sub: `${c.discipline ?? ""} · ${c.season ?? ""}`,
      })),
    }))
    .filter((g: NavGroup) => g.items.length);
}
