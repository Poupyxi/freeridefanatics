import type { HistoryRow } from "@/lib/data/types";

export interface PalmaresGroup { label: string; items: string[] }

/**
 * Palmarès groupé par compétition (port de rider_bio_html dans build.py) :
 * - la bio Notion est découpée en groupes « compétition » + résultats imbriqués ;
 * - les podiums enregistrés (places 1 à 3) produisent un groupe par compétition,
 *   « Top 1 × 2 • Manche A, Manche B » ;
 * - les notes éditoriales qui ne doublonnent pas un résultat officiel restent visibles.
 */
export function palmares(bio: string | null | undefined, history: HistoryRow[]): PalmaresGroup[] {
  let groups: PalmaresGroup[] = [];
  if (bio) {
    let normalized = String(bio).replace(/\\r\\n/g, "\n").replace(/\\n/g, "\n");
    // Un texte riche Notion peut aplatir les puces sur une seule ligne.
    if (!normalized.includes("\n")) {
      normalized = normalized.replace(/\s+-\s+(?=Top\s+\d)/g, "\n  - ").replace(/\s+\*\s+(?=[A-Z])/g, "\n* ");
    }
    let current: PalmaresGroup | null = null;
    for (let raw of normalized.split(/\r?\n/).map((l) => l.trimEnd()).filter((l) => l.trim())) {
      let stripped = raw.trim();
      if (stripped.toLowerCase().startsWith("palmarès")) {
        const rest = stripped.slice("palmarès".length).replace(/^[\s:•·-]+/, "");
        if (!rest) continue;
        stripped = raw = rest;
      }
      const indent = raw.length - raw.trimStart().length;
      const marker = /^[•●·*-]\s*/.exec(stripped);
      const text = marker ? stripped.slice(marker[0].length) : stripped;
      if (!text) continue;
      const nested = indent >= 2 || (marker !== null && marker[0].startsWith("-") && current !== null && indent > 0);
      if (nested && current) current.items.push(text);
      else {
        if (current && current.items.length) groups.push(current);
        current = { label: text, items: [] };
      }
    }
    if (current) groups.push(current);
  }

  // Podiums enregistrés, groupés par compétition.
  const byCategory = new Map<string, Map<number, string[]>>();
  for (const h of history) {
    const place = h.place;
    if (typeof place !== "number" || place < 1 || place > 3) continue;
    const category = (h.category ?? "").trim(), event = (h.event ?? "").trim();
    if (!category || !event) continue;
    const label = category.replace(/^UCI MTB World Cup DH/i, "UCI WC");
    const places = byCategory.get(label) ?? new Map<number, string[]>();
    byCategory.set(label, places);
    places.set(place, [...(places.get(place) ?? []), event]);
  }
  if (byCategory.size) {
    const generated: PalmaresGroup[] = [...byCategory].map(([label, places]) => ({
      label,
      items: [...places].sort((a, b) => a[0] - b[0]).map(([place, events]) => `Top ${place}${events.length > 1 ? ` × ${events.length}` : ""} • ${events.join(", ")}`),
    }));
    const text = generated.flatMap((g) => [g.label, ...g.items]).join(" ").toLowerCase();
    const tokens = ["hardline", "rampage", "cerro abajo", "project 17", "beyond gravity"];
    for (const g of groups) {
      const label = g.label.toLowerCase();
      if (tokens.some((t) => label.includes(t) && text.includes(t))) continue;
      if (!generated.some((x) => x.label === g.label)) generated.push(g);
    }
    groups = generated;
  }
  return groups;
}
