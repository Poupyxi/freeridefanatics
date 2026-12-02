"use client";
import { Suspense, useEffect, useRef } from "react";
import { applyMeta, pinMeta, usePath } from "@/lib/spa-nav";
import { useJson } from "@/lib/use-json";
import type { RiderView } from "@/lib/data/rider-view";
import RiderGrid from "../RiderGrid";
import RiderProfile from "../RiderProfile";
import { useSeason } from "../SeasonSwitch";

const LIST_META = {
  title: "All Riders | RidersFanatics",
  description: "Browse professional riders, bike setups, teams and season results across every competition tracked by RidersFanatics.",
  canonical: "/riders",
};

// Titre et description de /winter/riders.html de la prod, pour la liste en mode hiver.
const WINTER_LIST_META = {
  title: "Ski & Snowboard Riders — RidersFanatics",
  description: "Browse Ski and Snowboard athletes, teams and winter results tracked by RidersFanatics.",
  canonical: "/riders",
};

type View = { kind: "list" } | { kind: "profile"; slug: string | null };

function parse(path: string): View {
  const m = path.replace(/\/+$/, "").match(/^\/riders(?:\/([a-z0-9-]+))?$/);
  if (!m || !m[1]) return { kind: "list" };
  return { kind: "profile", slug: m[1] === "template" ? null : m[1] };
}

/**
 * Section « riders » : liste et fiche partagent le même composant, donc passer de l'une à l'autre ne recharge pas la page.
 * `initial` = vue de la coquille servie (le rendu serveur ne connaît pas l'URL réelle).
 * Une fiche par discipline : seul le gabarit VTT existe pour l'instant (ski et snowboard : /winter/riders, à venir).
 */
export default function RidersApp({ initial }: { initial: "list" | "profile" }) {
  const path = usePath();
  const view: View = path === null ? (initial === "list" ? { kind: "list" } : { kind: "profile", slug: null }) : parse(path);
  const first = useRef(true);
  const winter = useSeason() === "winter";

  const slug = view.kind === "profile" ? view.slug : null;
  const loaded = useJson<RiderView>(slug ? `/data/riders/${slug}.json` : null);

  // Après une navigation interne, met à jour le titre et les balises de partage (la 1ʳᵉ vue est déjà correcte).
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (view.kind === "list") applyMeta(LIST_META);
    else if (loaded.status === "ready" && loaded.data.slug === slug) {
      const s = loaded.data.seo;
      applyMeta({ title: s.absolute ? s.title : `${s.title} | RidersFanatics`, description: s.description, canonical: `/riders/${loaded.data.slug}`, image: s.image });
    }
  }, [view.kind, slug, loaded]);

  // Liste : titre de la saison affichée (la bascule hiver change aussi le titre de l'onglet).
  useEffect(() => {
    if (view.kind !== "list") return;
    if (!winter) { applyMeta(LIST_META); return; }
    return pinMeta(WINTER_LIST_META);
  }, [winter, view.kind]);

  if (view.kind === "list") {
    return (
      <section className="section" id="grid" style={{ paddingTop: 32 }}>
        <div className="wrap">
          <div className="directory-intro">
            {winter ? (
              <>
                <div className="label">Winter rider database</div>
                <h1>Professional Ski and Snowboard riders</h1>
                <p>Browse verified Ski and Snowboard athlete profiles, competition results, teams and documented equipment.</p>
              </>
            ) : (
              <>
                <div className="label">2026 rider database</div>
                <h1>Professional mountain bike riders and race setups</h1>
                <p>Browse verified rider profiles, competition results, teams and documented equipment. Use the filters to compare the men’s and women’s fields or search directly by rider, team or country.</p>
              </>
            )}
          </div>
          <Suspense fallback={null}><RiderGrid /></Suspense>
        </div>
      </section>
    );
  }
  return <RiderProfile slug={view.slug} />;
}
