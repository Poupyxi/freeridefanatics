import SiteChrome from "@/components/SiteChrome";

/** Même habillage que le site d'origine : classes home-page + seasonal-home autour de toute la page. */
export default function HomeLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="home-page seasonal-home">
      <SiteChrome>{children}</SiteChrome>
    </div>
  );
}
