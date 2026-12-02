export interface EquipmentItem {
  category: string;
  brand: string | null;
  model_detail: string | null;
  brand_model?: string | null;
  affiliate_link: string | null;
  amazon_link: string | null;
}
/** Une phase d'une manche (Qualifier ou Final), telle qu'exportée par sync_notion.py. */
export interface PhaseRow {
  result?: string | null;
  status?: string | null;
  time?: string | null;
  participated?: boolean;
  place?: number | null;
  points?: number | null;
}
export interface HistoryRow {
  year: number;
  event: string;
  category: string;
  result: string | null;
  place: number | null;
  points: number | null;
  status?: string | null;
  time?: string | null;
  participated?: boolean;
  stages?: Partial<Record<"Qualifier" | "Final", PhaseRow>>;
}
export interface Rider {
  photo?: import("@/lib/images").ImageSet;
  slug: string;
  name: string;
  display_name: string;
  gender_category: "Men Elite" | "Women Elite" | string;
  discipline: string;
  disciplines?: string[];
  country: string | null;
  country_code?: string | null;
  instagram: string | null;
  team: string | null;
  /** Historique Team ↔ Rider de Notion (une ligne par saison). */
  team_history?: { team?: string | null; season?: string | null }[];
  bio: string | null;
  age: number | null;
  hometown?: string | null;
  date_of_birth?: string | null;
  bike: { brand: string | null; model: string | null } | null;
  equipment: EquipmentItem[];
  competition_history: HistoryRow[];
  season?: number;
}
