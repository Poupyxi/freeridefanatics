import type { MetadataRoute } from "next";
import { IS_PREPROD, SITE_URL } from "@/lib/site";

export const dynamic = "force-static";

export default function robots(): MetadataRoute.Robots {
  return IS_PREPROD
    ? { rules: { userAgent: "*", disallow: "/" } }
    : { rules: { userAgent: "*", allow: "/", disallow: ["/riders/template"] }, sitemap: `${SITE_URL}/sitemap.xml` };
}
