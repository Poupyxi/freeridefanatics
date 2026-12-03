/** Date du jour du visiteur au format AAAA-MM-JJ (fuseau local, pas UTC). */
export function localToday(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/**
 * Vrai quand le dernier jour du calendrier (inclus, AAAA-MM-JJ) est antérieur à aujourd'hui :
 * le bouton « Add full season to calendar » n'a alors plus d'intérêt. Une date absente
 * ou illisible laisse le bouton visible.
 */
export function isCalendarOver(lastDay: string | null | undefined, today: string = localToday()): boolean {
  if (!lastDay || !/^\d{4}-\d{2}-\d{2}$/.test(lastDay)) return false;
  return lastDay < today;
}

/** Masque les boutons « Add to calendar » dont toutes les dates sont passées. */
export function hidePastCalendarCtas(root: ParentNode, today: string = localToday()): void {
  root.querySelectorAll<HTMLElement>("[data-calendar-end]").forEach((el) => {
    el.hidden = isCalendarOver(el.getAttribute("data-calendar-end"), today);
  });
}
