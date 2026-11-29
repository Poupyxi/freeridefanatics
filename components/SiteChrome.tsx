import type { ReactNode } from "react";
import SiteHeader from "./SiteHeader";
import SiteFooter from "./SiteFooter";
import FooterAd from "./FooterAd";
import { competitionMenu } from "@/lib/nav";
import { getRiders } from "@/lib/data/riders";
import { ADS_CLIENT, ADS_LIVE, ADS_SLOT, IS_PREPROD } from "@/lib/site";

/** En-tête + contenu + pied de page communs à toutes les pages. */
export default function SiteChrome({ children, beforeFooter }: { children: ReactNode; beforeFooter?: ReactNode }) {
  return (
    <>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <SiteHeader groups={competitionMenu()} riderCount={getRiders().length} />
      <main id="main-content">{children}</main>
      {beforeFooter}
      <FooterAd live={ADS_LIVE} client={ADS_CLIENT} slot={ADS_SLOT} preview={IS_PREPROD} />
      <SiteFooter />
    </>
  );
}
