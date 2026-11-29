import "server-only";
import tables from "@/data/equipment-tables.json";
import { getRiders } from "@/lib/data/riders";
import type { Rider } from "@/lib/data/types";
import { imageSet, type ImageSet } from "@/lib/images";
import { normText, slugify } from "./text";
import { equipmentPhotoFile } from "./equipment-photo";

const ALIASES = new Map(tables.aliases.map(([c, b, m, nb, nm]) => [`${c}|${b}|${m}`, [nb, nm] as const]));
const BRANDS = tables.brandDisplay as Record<string, string>;
const PLURALS = tables.plurals as Record<string, string>;
const GROUP_MAP = tables.groupMap as Record<string, string>;
export const GROUP_ORDER = tables.groupOrder as string[];
export const GROUP_CONTENT = tables.groupContent as unknown as Record<string, [string, string]>;

export function canonicalProduct(category: string, brand: string | null, model: string | null): [string, string] {
  const hit = ALIASES.get(`${category}|${normText(brand)}|${normText(model)}`);
  if (hit) return [hit[0], hit[1]];
  return [BRANDS[normText(brand)] ?? (brand ?? "").trim(), (model ?? "").trim()];
}

export function prettifyCategory(cat: string): string {
  if (cat === "Disk") return "Brake Rotor";
  if (cat === cat.toUpperCase()) return cat[0] + cat.slice(1).toLowerCase();
  return cat.replace(/(?<!^)(?=[A-Z])/g, " ");
}
export const categoryPlural = (cat: string) => PLURALS[cat] ?? prettifyCategory(cat) + "s";
export const categorySlug = (cat: string) => slugify(cat);
export const categoryGroup = (cat: string) => GROUP_MAP[cat] ?? "Frame & suspension";

export interface Product {
  id: string; category: string; brand: string; model: string; points: number;
  riders: Rider[]; link: string | null; amazon: string | null; image: ImageSet | null;
}
export interface Category { category: string; slug: string; plural: string; group: string; products: Product[]; riderCount: number }

const mainModel = (detail: string | null) => (detail ?? "").split(";")[0].trim();

let cache: Category[] | null = null;

export function getCategories(): Category[] {
  if (cache) return cache;
  const riders = getRiders();
  const cats = new Map<string, Map<string, Product>>();
  for (const r of riders) {
    const pts = r.competition_history.reduce((s, h) => s + (h.points ?? 0), 0);
    const seen = new Set<string>();
    for (const e of r.equipment) {
      const model = mainModel(e.model_detail);
      if (!model || !e.brand) continue; // pas de produit sans modèle
      const [brand, m] = canonicalProduct(e.category, e.brand, model);
      const key = `${normText(brand)}|${normText(m)}`;
      if (seen.has(`${e.category}|${key}`)) continue;
      seen.add(`${e.category}|${key}`);
      const list = cats.get(e.category) ?? new Map<string, Product>();
      const p = list.get(key) ?? {
        id: `${slugify(e.category)}-${slugify(brand)}-${slugify(m)}`, category: e.category, brand, model: m,
        points: 0, riders: [], link: null, amazon: null, image: null,
      };
      p.points += pts; p.riders.push(r);
      p.link ??= e.affiliate_link || e.amazon_link || null;
      p.amazon ??= e.amazon_link || null;
      list.set(key, p); cats.set(e.category, list);
    }
  }
  cache = [...cats.entries()].map(([category, map]) => {
    const products = [...map.values()].map((p) => ({ ...p, image: equipmentImage(p.category, p.brand, p.model) }));
    products.sort((a, b) => b.riders.length - a.riders.length || b.points - a.points || a.brand.localeCompare(b.brand) || a.model.localeCompare(b.model));
    return {
      category, slug: categorySlug(category), plural: categoryPlural(category), group: categoryGroup(category), products,
      riderCount: new Set(products.flatMap((p) => p.riders.map((r) => r.slug))).size,
    };
  });
  return cache;
}
export const getCategory = (slug: string) => getCategories().find((c) => c.slug === slug);

/** Photo d'un équipement de rider (même clé que les catalogues : catégorie-marque-modèle canoniques). */
export function equipmentImage(category: string, brand: string | null, modelDetail: string | null, riderSlug = "", riderName = ""): ImageSet | null {
  const model = mainModel(modelDetail);
  if (!model || !brand) return null;
  const file = equipmentPhotoFile(category, brand, model, riderSlug, riderName);
  return file ? imageSet(`/img/equipment/${file}`, 600, 600, true) : null;
}

/** Ordre des slides « Best Equipment » (CAROUSEL_CATEGORY_ORDER dans build.py). */
const CAROUSEL_ORDER = ["Frame", "Fork", "RearShock", "Handlebar", "Stem", "Spacer", "Wheels", "Hub", "Tires", "BrakeLever", "Crankset", "Derailleur", "Pedals", "Saddle", "DropperPost", "SeatClamp", "Helmet", "Goggles", "Protection", "Shoes"];

/** Catégories avec assez de données : 3+ modèles et 8+ riders ; podium classé par points. */
export function carouselCategories(): Category[] {
  const enough = (c: Category) => c.products.length >= 3 && c.products.reduce((n, p) => n + p.riders.length, 0) >= 8;
  const all = getCategories().filter(enough);
  const ordered = [...CAROUSEL_ORDER.map((k) => all.find((c) => c.category === k)).filter((c): c is Category => !!c), ...all.filter((c) => !CAROUSEL_ORDER.includes(c.category))];
  return ordered.map((c) => ({ ...c, products: [...c.products].sort((a, b) => b.points - a.points) }));
}
