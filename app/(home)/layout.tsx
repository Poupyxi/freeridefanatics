import SiteChrome from "@/components/SiteChrome";
import PromoStrip from "@/components/home/PromoStrip";

/** Même habillage que le site d'origine : classes home-page + seasonal-home autour de toute la page. */
export default function HomeLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="home-page seasonal-home">
      <SiteChrome beforeFooter={<PromoStrip />}>{children}</SiteChrome>
    </div>
  );
}
