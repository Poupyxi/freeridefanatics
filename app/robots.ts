import type { MetadataRoute } from "next";
import { IS_PREPROD, SITE_URL } from "@/lib/site";

export const dynamic = "force-static";

/** Robots d'entraînement d'IA : tout le site leur est interdit (le .htaccess refuse aussi ceux qui l'ignorent). */
const AI_TRAINING_BOTS = [
  "GPTBot", "ClaudeBot", "anthropic-ai", "CCBot", "Google-Extended", "Applebot-Extended", "Bytespider",
  "Meta-ExternalAgent", "FacebookBot", "Amazonbot", "cohere-ai", "cohere-training-data-crawler", "Diffbot",
  "ImagesiftBot", "omgili", "Timpibot", "AI2Bot", "YouBot", "PerplexityBot", "DataForSeoBot",
];
/** Robots de réponse des assistants IA : ils peuvent citer le site, mais pas aspirer fiches riders et équipement. */
const AI_ANSWER_BOTS = ["OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "Perplexity-User", "MistralAI-User"];

/** Contenu protégé (fiches riders, équipement, comparateur) et lien piège /hp/ (y aller bannit l'IP 24 h). */
const PROTECTED = ["/riders/", "/equipment", "/compare", "/data/riders/"];

export default function robots(): MetadataRoute.Robots {
  return IS_PREPROD
    ? { rules: { userAgent: "*", disallow: "/" } }
    : {
        rules: [
          // Moteurs de recherche : tout le site (Google lit les données des fiches dans la page, pas dans /data/riders/<slug>.json).
          { userAgent: "*", allow: ["/", "/data/riders/index.json"], disallow: ["/riders/template", "/data/riders/", "/hp/"] },
          { userAgent: AI_TRAINING_BOTS, disallow: "/" },
          { userAgent: AI_ANSWER_BOTS, allow: "/", disallow: [...PROTECTED, "/hp/"] },
        ],
        sitemap: `${SITE_URL}/sitemap.xml`,
      };
}
