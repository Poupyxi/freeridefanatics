/**
 * Corrige les titres et descriptions Google des pages de compétition reprises de la prod (build.py).
 * Notion met l'année dans les noms (« UCI World Series - 2026 », « Leogang - 2026 ») et build.py la rajoute :
 * « UCI World Series - 2026 2026 », « La Thuile - 2027 2026 » (2026 codé en dur pour les manches à venir).
 */

/** Une seule année, la première (celle du nom Notion) : « X - 2026 2026 » -> « X 2026 », « X - 2027 2026 » -> « X 2027 ». */
export const fixRepeatedYear = (s: string) => s.replace(/\s*[-–]?\s*\b(20\d{2})\b(?:\s+20\d{2}\b)+/g, " $1").replace(/\s{2,}/g, " ").trim();

/** Nom sans l'année finale ni le tiret qui la précédait (« Leogang - 2026 », « Leogang - » -> « Leogang »). */
export const withoutYear = (s: string) => s.replace(/\s*[-–]?\s*(?:\b20\d{2}\b)?\s*[-–]?\s*$/, "").trim();

const norm = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

/** Première variante qui tient dans 75 caractères avec « | RidersFanatics » (title_with_site de build.py). */
export const pickTitle = (variants: string[]) => variants.find((v) => `${v} | RidersFanatics`.length <= 75) ?? variants[variants.length - 1];

export interface RoundTitleContext { series: string; season: number; event: string }

/**
 * Titre d'une manche : année unique, nom de la manche toujours présent (sinon les 8 manches d'une saison
 * partagent le même titre), et « Upcoming UCI Downhill Event » seulement pour une compétition UCI de descente.
 */
export function roundTitle(title: string, ctx: RoundTitleContext, uciDownhill: boolean): string {
  const series = withoutYear(ctx.series);
  const event = withoutYear(ctx.event);
  let t = fixRepeatedYear(title);
  if (!uciDownhill && /\|\s*Upcoming UCI Downhill Event$/.test(t)) {
    const head = t.replace(/\s*\|\s*Upcoming UCI Downhill Event$/, "");
    t = pickTitle([`${head} | Upcoming ${series} Event`, `${head} | ${series}`, `${head} | Upcoming Event`]);
  }
  if (event && !norm(t).includes(norm(event))) {
    const action = t.match(/:\s*([^:|]+)$/)?.[1]?.trim() || "Event Details";
    t = pickTitle([`${series} – ${event} ${ctx.season}: ${action}`, `${event} ${ctx.season} – ${series}: ${action}`, `${event} ${ctx.season}: ${action}`]);
  }
  return t;
}

/** Titre visible <h1> de la prod : « Leogang - » -> « Leogang ». */
export const fixHeading = (html: string) => html.replace(/(<h1\b[^>]*>[^<]*?)\s*[-–]\s*(<\/h1>)/g, "$1$2");
