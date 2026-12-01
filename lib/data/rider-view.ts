import type { ImageSet } from "@/lib/images";

/** Contrat du JSON publié pour chaque rider : /data/riders/<slug>.json (lu par le gabarit, jamais pré-rendu). */
export interface EquipItemView {
  category: string;
  categorySlug: string;
  title: string;
  detail: string;
  image: ImageSet | null;
  details: string | null;
  amazon: string | null;
}
export interface BannerPart { slot: "frame" | "fork" | "shock"; category: string; title: string; image: ImageSet; href: string | null; reveal?: { sketch: string; draw: string } }
export interface EquipGroupView { name: string; icon: "Chassis" | "Cockpit" | "Drivetrain" | "Wheels & Tyres" | "Protection" | "Other"; items: EquipItemView[] }
/** Une ligne de résultats : phases Qualifier et Final côte à côte, lien vers la page de la manche si elle existe. */
export interface StageCell { label: string; points: number | null }
export interface ResultRow { year: number; event: string; href: string | null; q: StageCell; f: StageCell; points: number | null; cls: string; competition: string }
export interface RiderView {
  discipline: "bike" | "ski" | "snowboard";
  slug: string;
  name: string;
  team: string | null;
  /** Logo de la team (public/img/teams), negative = à inverser sur fond clair. */
  teamLogo?: { src: string; negative: boolean } | null;
  country: string | null;
  gender: "men" | "women";
  category: string;
  points: number;
  hometown: string | null;
  age: number | null;
  born: string | null;
  instagram: { handle: string; url: string } | null;
  /** Palmarès groupé par compétition (rider_bio_html de build.py). */
  achievements: { label: string; items: string[] }[];
  photo: ImageSet | null;
  hero: ImageSet | null;
  initials: string;
  banner: BannerPart[];
  groups: EquipGroupView[];
  /** Vélo de la team (dossier Drive « Team bike ») quand aucun équipement n'est lié au rider, saison la plus récente d'abord. */
  teamBikes?: { team: string; year: number; label: string; image: ImageSet; logo: { src: string; negative: boolean } | null }[];
  flat: { category: string; label: string }[];
  /** Fiche ski / snowboard de la prod (HTML de <main>), affichée telle quelle à la place du gabarit VTT. */
  prodHtml?: string;
  /** Setup ski / snowboard structuré (export_competition_pages.py) : vitrine du ski puis une ligne par équipement. */
  winter?: WinterSetupView;
  season: number;
  results: { rows: ResultRow[]; competitions: { name: string; count: number }[] };
  related: { slug: string; name: string; team: string | null; points: number }[];
  /** absolute : titre complet de la prod, sans le suffixe « | RidersFanatics ». */
  seo: { title: string; description: string; image: string; ld: Record<string, unknown>; absolute?: boolean };
}

/** Ligne de /data/riders/index.json : de quoi afficher la grille et filtrer sans charger chaque fiche. */
export interface RiderIndexRow {
  discipline: "bike" | "ski" | "snowboard";
  /** Toutes les disciplines du rider (un rider multisport apparaît en été et en hiver). */
  disciplines: ("bike" | "ski" | "snowboard")[];
  slug: string; name: string; team: string | null; country: string | null; countryCode: string | null;
  gender: "men" | "women"; category: string; points: number; photo: ImageSet | null; initials: string;
}
export interface RiderIndex { generatedAt: string; riders: RiderIndexRow[] }

export type WinterGearView = {
  category: string; label: string; brand: string; model: string; title: string; detail: string;
  image: string | null; front: string | null; back: string | null;
  users: number; total: number; href: string; details: string | null; amazon: string | null;
};
export type WinterSetupView = {
  sport: "ski" | "snowboard"; h1: string; subtitle: string;
  primary: WinterGearView | null; gear: WinterGearView[]; missing: string[];
  same: { slug: string; name: string }[];
};
