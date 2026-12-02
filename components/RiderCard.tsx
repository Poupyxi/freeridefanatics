import Picture from "./Picture";
import { spaClick, warm } from "@/lib/spa-nav";
import type { RiderIndexRow } from "@/lib/data/rider-view";

/** Carte d'origine (.rider-card). Vrai lien <a> (robots, clic droit) ; le clic simple ouvre la fiche sans rechargement. */
export default function RiderCard({ rider, priority }: { rider: RiderIndexRow; priority?: boolean }) {
  return (
    <a className="rider-card" href={`/riders/${rider.slug}`} data-category={rider.category} onClick={spaClick(`/riders/${rider.slug}`)} {...warm(`/data/riders/${rider.slug}.json`)}>
      <div className="photo">
        {rider.photo ? <Picture image={rider.photo} alt={rider.name} priority={priority} /> : <span className="initials">{rider.initials}</span>}
        <span className="badge">{rider.category}</span>
      </div>
      <div className="info">
        <span className="country">{rider.country ?? "—"}</span>
        <h3>{rider.name}</h3>
        <span className="team">{rider.team ?? "Privateer"}</span>
      </div>
    </a>
  );
}
