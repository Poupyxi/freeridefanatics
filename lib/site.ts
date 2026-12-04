export const BUILD_ENV = process.env.RF_BUILD_ENV === "preprod" ? "preprod" : "production";
export const IS_PREPROD = BUILD_ENV === "preprod";
export const SITE_URL =
  process.env.RF_SITE_URL ?? (IS_PREPROD ? "https://preprod.ridersfanatics.com" : "https://ridersfanatics.com");

export const CONTACT_EMAIL = "contact@ridersfanatics.com";

// Publicité : aperçu par défaut ; annonces réelles seulement avec RF_ADS_MODE=live (voir ADVERTISING.md).
export const ADS_LIVE = process.env.RF_ADS_MODE === "live" && !IS_PREPROD;
export const ADS_CLIENT = process.env.RF_ADS_CLIENT ?? "ca-pub-6372404738608947";
export const ADS_SLOT = process.env.RF_ADS_SLOT ?? "7556439197";
export const GTM_ID = "GTM-K5JPKT2K";
export const FUNDING_CHOICES_SRC = "https://fundingchoicesmessages.google.com/i/pub-6372404738608947?ers=1";

// Comptes officiels affichés dans le pied de page.
export const SOCIAL_LINKS = [
  { id: "instagram", label: "Instagram", url: "https://www.instagram.com/ridersfanatics/" },
  { id: "youtube", label: "YouTube", url: "https://www.youtube.com/channel/UCGhBFHd5sEUrKATCLLqpoSQ" },
  { id: "tiktok", label: "TikTok", url: "https://www.tiktok.com/@ridersfanatics" },
  { id: "facebook", label: "Facebook", url: "https://www.facebook.com/1494188107118489" },
] as const;
