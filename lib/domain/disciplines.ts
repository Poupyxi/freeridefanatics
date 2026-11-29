import type { Rider } from "@/lib/data/types";

/**
 * Les riders sont répartis par discipline, chacune avec son propre gabarit de fiche :
 *   bike (VTT descente) -> /riders/<slug>            (fait)
 *   ski / snowboard     -> /winter/riders/<slug>     (à venir)
 * Port de rider_disciplines / rider_has_discipline / rider_has_winter_discipline (build.py) :
 * - le snapshot Notion fournit toujours `disciplines` ; un rider sans discipline n'est publié nulle part ;
 * - un rider multisport apparaît dans chacune de ses disciplines ;
 * - seul l'ancien fichier legacy (sans `disciplines`) retombe sur le champ `discipline`.
 */
export type Discipline = "bike" | "ski" | "snowboard";
type WithDisciplines = Pick<Rider, "discipline"> & { disciplines?: string[] | string | null };

export function riderDisciplines(r: WithDisciplines): string[] {
  if (r.disciplines !== undefined && r.disciplines !== null) {
    const list = typeof r.disciplines === "string" ? [r.disciplines] : r.disciplines;
    return list.filter((d): d is string => typeof d === "string" && d.trim() !== "").map((d) => d.trim());
  }
  const legacy = typeof r.discipline === "string" ? r.discipline.trim() : "";
  return legacy ? [legacy] : [];
}

export function hasDiscipline(r: WithDisciplines, d: Discipline): boolean {
  const list = riderDisciplines(r);
  if (d === "bike") {
    const explicit = r.disciplines !== undefined && r.disciplines !== null;
    return explicit
      ? list.some((x) => x.toLowerCase() === "bike downhill")
      : list.some((x) => x.toLowerCase().includes("downhill"));
  }
  return list.some((x) => x.toLowerCase().replace(/-/g, " ").split(/\s+/).includes(d));
}
