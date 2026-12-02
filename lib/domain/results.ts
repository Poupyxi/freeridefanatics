import type { HistoryRow, PhaseRow } from "@/lib/data/types";
import { POINTS_LADDERS, type Gender } from "./ladders";
import { ordinal } from "./text";

/**
 * Résultats d'une manche : phases Qualifier et Final (port de result_stage, stage_result_summary, history_place…
 * de build.py). Les anciens exports sans `stages` sont lus comme une phase Final unique.
 */
export type Stage = "Qualifier" | "Final";
export const STAGES: Stage[] = ["Qualifier", "Final"];
type Result = PhaseRow & { category?: string };

const ALIASES: Record<string, string> = { FINISHER: "Finisher", FINISHED: "Finisher", FIN: "Finisher", DNF: "DNF", DNS: "DNS", DSQ: "DSQ", DQ: "DSQ", DISQUALIFIED: "DSQ" };
const STATUS_ORDER: Record<string, number> = { Finisher: 1, DNF: 2, DSQ: 3, DNS: 4 };

export function resultStatus(r: Pick<Result, "status" | "result">): string | null {
  let value = r.status as string | null | undefined;
  if (!value) {
    const label = String(r.result ?? "").toUpperCase();
    value = ["DNF", "DNS", "DSQ", "DQ", "FINISHER"].find((t) => new RegExp(`\\b${t}\\b`).test(label)) ?? null;
  }
  return ALIASES[String(value ?? "").toUpperCase().replace(/[^A-Z]+/g, "")] ?? null;
}

/** DNS n'est pas un départ ; DNF et DSQ en sont un même sans temps. `participated` fait foi quand il existe. */
export function countsAsStart(r: Result): boolean {
  if (typeof r.participated === "boolean") return r.participated;
  return resultStatus(r) !== "DNS";
}

export const hasPoints = (r: Pick<Result, "points">) => Number(r.points) > 0;

/** Position finale d'une ligne : la place saisie, sinon (sans statut) le barème de points. */
export function historyPlace(r: Result, gender: Gender = "men"): number | null {
  if (r.place != null) return r.place;
  if (r.result) return null; // DNS / DNF / DSQ : pas de position
  if (!hasPoints(r)) return null;
  const i = (POINTS_LADDERS[gender] as readonly number[]).indexOf(Number(r.points));
  return i >= 0 ? i + 1 : null;
}

export function resultStage(h: HistoryRow | Result, stage: Stage): PhaseRow | null {
  const stages = (h as HistoryRow).stages;
  if (stages && Object.keys(stages).length) return stages[stage] ?? null;
  return stage === "Final" ? (h as PhaseRow) : null;
}

/** Libellé et points publiés pour une phase (« — » si la phase n'existe pas). */
export function stageSummary(h: HistoryRow, stage: Stage, gender: Gender = "men"): { label: string; points: number | null } {
  const phase = resultStage(h, stage);
  if (!phase) return { label: "—", points: null };
  const place = historyPlace(phase, gender);
  const ordinalLabel = place != null ? ordinal(place) : null;
  return { label: String(phase.result || ordinalLabel || resultStatus(phase) || "—"), points: phase.points ?? null };
}

/** Temps de course affichable, sans confondre un statut (DNF…) avec un temps. */
export function timeValue(r: Pick<Result, "time">): string {
  const v = String(r.time ?? "").trim();
  return v && resultStatus({ result: v }) === null ? v : "";
}

/** Tri d'une manche : classés, puis Finisher < DNF < DSQ < DNS, puis points, puis nom. */
export function roundSortKey(place: number | null, status: string | null, points: number | null, name: string): [number, number, number, string] {
  const bucket = place != null ? 0 : STATUS_ORDER[status ?? ""] ?? 5;
  return [bucket, place ?? 9999, -(points ?? 0), name];
}
export function compareRound(a: ReturnType<typeof roundSortKey>, b: ReturnType<typeof roundSortKey>): number {
  return a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || a[3].localeCompare(b[3]);
}
