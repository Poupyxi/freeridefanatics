"use client";
import { useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { RiderIndex, RiderIndexRow } from "@/lib/data/rider-view";
import { useJson } from "@/lib/use-json";
import RiderCard from "./RiderCard";
import { useSeason } from "./SeasonSwitch";

const sports = (r: RiderIndexRow) => r.disciplines ?? [r.discipline];

/** Filtres + recherche d'origine (.filters / .filter-btn / .search-input), état conservé dans l'URL (?filter=&q=). */
export default function RiderGrid() {
  const loaded = useJson<RiderIndex>("/data/riders/index.json");
  // Comme la prod : riders VTT en été, ski et snowboard en hiver (bascule du header).
  const season = useSeason();
  const winter = season === "winter";
  const all = loaded.status === "ready" ? loaded.data.riders : null;
  const riders: RiderIndexRow[] = useMemo(() => (all ?? []).filter((r) => winter ? sports(r).some((d) => d !== "bike") : sports(r).includes("bike")), [all, winter]);
  const sp = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const wanted = sp.get("filter") ?? "all";
  const filter = !winter && (wanted === "ski" || wanted === "snowboard") ? "all" : wanted;
  const q = sp.get("q") ?? "";

  const update = (patch: Record<string, string>) => {
    const next = new URLSearchParams(sp.toString());
    for (const [k, v] of Object.entries(patch)) { if (v && v !== "all") next.set(k, v); else next.delete(k); }
    const qs = next.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  };

  const men = riders.filter((r) => r.gender === "men").length;
  const women = riders.filter((r) => r.gender === "women").length;
  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return riders.filter((r) => {
      if (filter === "men" && r.gender !== "men") return false;
      if (filter === "women" && r.gender !== "women") return false;
      if ((filter === "ski" || filter === "snowboard") && !sports(r).includes(filter)) return false;
      return !needle || `${r.name} ${r.country ?? ""} ${r.team ?? ""} ${r.category}`.toLowerCase().includes(needle);
    });
  }, [riders, filter, q]);

  const ready = loaded.status === "ready";
  const btn = (id: string, label: string, count?: number) => (
    <button className={`filter-btn${filter === id ? " active" : ""}`} type="button" aria-pressed={filter === id} onClick={() => update({ filter: id })}>
      {label}{ready ? ` (${count})` : ""}
    </button>
  );

  return (
    <>
      <div className="filters" aria-label="Filter rider directory">
        {btn("all", "All", riders.length)}
        {btn("men", "Men", men)}
        {btn("women", "Women", women)}
        {winter && btn("ski", "Ski", riders.filter((r) => sports(r).includes("ski")).length)}
        {winter && btn("snowboard", "Snowboard", riders.filter((r) => sports(r).includes("snowboard")).length)}
        <label className="search-label">
          <span className="visually-hidden">Search riders</span>
          <input className="search-input" type="search" placeholder="Search a rider, team, country..." defaultValue={q} onChange={(e) => update({ q: e.target.value })} />
        </label>
      </div>
      <p className="visually-hidden" aria-live="polite">{ready ? `${list.length} riders` : ""}</p>
      <div className="grid-riders" data-rider-grid>
        {list.map((r, i) => <RiderCard key={r.slug} rider={r} priority={i < 4} />)}
      </div>
      {loaded.status === "loading" && <p className="data-note" aria-busy="true">Loading riders…</p>}
      {loaded.status === "error" && <p className="data-note">Riders could not be loaded. Please retry.</p>}
      {ready && list.length === 0 && <p className="data-note">No rider matches this search.</p>}
    </>
  );
}
