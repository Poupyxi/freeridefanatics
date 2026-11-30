import type { ReactNode } from "react";
import SiteHeader from "./SiteHeader";
import SiteFooter from "./SiteFooter";
import FooterAd from "./FooterAd";
import PromoStrip from "./home/PromoStrip";
import CompareTray from "./compare/CompareTray";
import { competitionMenu } from "@/lib/nav";
import { getRiders } from "@/lib/data/riders";
import { ADS_CLIENT, ADS_LIVE, ADS_SLOT, IS_PREPROD } from "@/lib/site";

/** En-tête + contenu + bloc de 3 cartes + pied de page communs à toutes les pages. */
export default function SiteChrome({ children }: { children: ReactNode }) {
  return (
    <>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <SiteHeader years={competitionMenu()} riderCount={getRiders().length} />
      <main id="main-content">{children}</main>
      <PromoStrip />
      <FooterAd live={ADS_LIVE} client={ADS_CLIENT} slot={ADS_SLOT} preview={IS_PREPROD} />
      <SiteFooter />
      <CompareTray />
    </>
  );
}
