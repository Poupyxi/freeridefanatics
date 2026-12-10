/** Contenu de out/data/sitemap-paths.json, lu par public/sitemap.php (un sitemap par section, plus l'index). */
export const SITEMAP_SECTIONS = ["pages", "riders", "competitions", "equipment", "guides"] as const;
export type SitemapSection = (typeof SITEMAP_SECTIONS)[number];
/** Chemin de la page, date W3C de la dernière modification du contenu, chemins des images principales. */
export interface SitemapEntry { path: string; lastmod?: string; images?: string[] }
