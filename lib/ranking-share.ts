type RankingShare = { mount: (root: HTMLElement) => () => void };

/**
 * Boutons « Share » repris de l'ancienne préprod (public/js/ranking-share.js) : image de la
 * compétition, de l'épreuve, du classement, ou d'une saison entière depuis le hub Compétitions.
 * Le script n'est chargé que si la page contient ses données (préprod seulement).
 */
export function mountRankingShare(el: HTMLElement): () => void {
  if (!el.querySelector("#ranking-share-data, [data-year-share-payload]")) return () => {};
  const w = window as Window & { RFRankingShare?: RankingShare };
  let unmount: (() => void) | null = null;
  let active = true;
  const run = () => { if (active && !unmount && w.RFRankingShare) unmount = w.RFRankingShare.mount(el); };
  if (w.RFRankingShare) run();
  else {
    document.addEventListener("rf-ranking-share-ready", run, { once: true });
    if (!document.querySelector("script[data-ranking-share]")) {
      const s = document.createElement("script");
      s.src = "/js/ranking-share.js";
      s.async = true;
      s.dataset.rankingShare = "1";
      document.head.appendChild(s);
    }
  }
  return () => { active = false; document.removeEventListener("rf-ranking-share-ready", run); unmount?.(); };
}
