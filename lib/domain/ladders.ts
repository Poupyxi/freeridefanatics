/** Barèmes de points (port de validate.py). Hommes et femmes divergent après la 6e place. */
export const POINTS_LADDERS = {
  men: [200, 160, 140, 125, 110, 95, 90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 44, 43, 42, 41, 40, 39, 38, 37, 36, 35, 34, 33, 32, 31, 30],
  women: [200, 160, 140, 125, 110, 95, 80, 70, 60, 55, 50, 45, 40, 35, 30],
} as const;

export type Gender = "men" | "women";

export const genderOf = (category: string | null | undefined): Gender =>
  /^women/i.test(category ?? "") ? "women" : "men";

export function pointsForPlace(gender: Gender, place: number): number | null {
  return POINTS_LADDERS[gender][place - 1] ?? null;
}

const NOT_STARTED = new Set(["DNS"]);
const DNX = new Set(["DNS", "DNF", "DSQ", "DQ", "DNQ", "OTL"]);

/** DNS n'est pas une participation ; DNF et DSQ en sont une même sans temps. */
export function isParticipation(result: string | null | undefined, status?: string | null): boolean {
  const s = (status ?? result ?? "").toString().trim().toUpperCase();
  if (!s) return true;
  return !NOT_STARTED.has(s);
}
export const isDnx = (result: string | null | undefined) => DNX.has((result ?? "").trim().toUpperCase());
