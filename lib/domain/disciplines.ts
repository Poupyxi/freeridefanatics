import type { Rider } from "@/lib/data/types";

/**
 * Les riders sont répartis par discipline, chacune avec son propre gabarit de fiche :
 *   bike (VTT descente) -> /riders/<slug>            (fait)
 *   ski / snowboard     -> /winter/riders/<slug>     (à venir)
 * La discipline vient du champ Notion `disciplines` (ex. « Bike Downhill », « Ski Freeride »), sinon du champ `discipline`.
 */
export type Discipline = "bike" | "ski" | "snowboard";

export function disciplineOf(r: Pick<Rider, "discipline"> & { disciplines?: string[] }): Discipline {
  const text = [...(r.disciplines ?? []), r.discipline ?? ""].join(" ").toLowerCase();
  if (/snowboard/.test(text)) return "snowboard";
  if (/\bski\b|skiing|freeski/.test(text)) return "ski";
  return "bike";
}
