import type { StandingsView } from "@/lib/view/standings";

/** Contrat de /data/competitions/<id>.json : tout ce qu'il faut pour la page compétition, ses classements et ses manches. */
export interface RoundView { slug: string; name: string; event: string; place: string; month: string; index: number; winners: { men: Winner | null; women: Winner | null } }
export interface Winner { slug: string; name: string; result: string }
export interface RoundResultRow { slug: string; name: string; team: string | null; nation: string; result: string; time: string | null; points: number | null }
export interface RoundTeamRow { rank: number; team: string; riders: string[]; count: number; points: number | null }
export interface StageView { men: RoundResultRow[]; women: RoundResultRow[]; teams: RoundTeamRow[] }
/** Résultats d'une manche, par phase (Qualifier / Final). Les anciennes données n'ont que la phase Final. */
export interface RoundResults { stages: ("Qualifier" | "Final")[]; byStage: Partial<Record<"Qualifier" | "Final", StageView>>; counts: { men: number; women: number } }
export interface CompetitionView {
  id: string; name: string; shortName: string; sport: string; discipline: string; season: number;
  logo?: { src: string; name: string };
  rounds: RoundView[];
  overview: { events: number; ridersScored: number; teams: number; leaders: { men: Leader | null; women: Leader | null } };
  standings: StandingsView;
  results: Record<string, RoundResults>;
  /** Pages de la prod (build.py), contenu de <main> aux URL du site Next : prioritaires sur le rendu React quand elles existent. */
  pagesPartial?: boolean;
  pages?: { season: ProdPage; riders: ProdPage; standings?: ProdPage; rounds: Record<string, ProdPage>; roundOrder: string[] };
  /** Métadonnées par vue, injectées par competition.php : clés "overview", "standings", "round:<slug>". */
  /** absolute : titre complet de la prod, sans le suffixe « | RidersFanatics ». */
  seo: Record<string, { title: string; description: string; absolute?: boolean }>;
}
export interface ProdPage { title: string; description: string; html: string }
export interface Leader { slug: string; name: string; points: number }
/** Carte du hub telle que la calcule build.py : statut d'après les dates, compteurs non nuls, date de la dernière course. */
export interface CompetitionCard { status: string; statusClass: string; stats: [number, string][]; latestRaceDate: string; displayName: string }
export interface CompetitionIndexRow { id: string; name: string; shortName: string; sport: string; discipline: string; season: number; logo?: { src: string; name: string }; rounds: number; riders: number; teams: number; card?: CompetitionCard }
/** Données du partage d'une saison entière (build.py, competition_year_share_payload), par saison été/hiver puis par année. Préprod seulement. */
export type YearShare = Partial<Record<"summer" | "winter", Record<string, unknown>>>;
export interface CompetitionIndex { generatedAt: string; competitions: CompetitionIndexRow[]; yearShare?: YearShare }
