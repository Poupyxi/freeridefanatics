import type { Metadata } from "next";
import LegalPage, { legalMeta } from "@/components/LegalPage";
import { staticPage } from "@/lib/data/static-pages";

/** Page About de la prod (build_trust_pages) ; sans export, repli sur la page éditoriale locale. */
export function generateMetadata(): Metadata {
  const page = staticPage("about");
  return page ? { title: { absolute: page.title }, description: page.description, alternates: { canonical: "/about" } } : legalMeta("about");
}

export default function Page() {
  const page = staticPage("about");
  return page ? <div dangerouslySetInnerHTML={{ __html: page.html }} /> : <LegalPage slug="about" />;
}
