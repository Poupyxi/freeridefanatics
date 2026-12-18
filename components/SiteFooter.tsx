import Link from "next/link";
import fs from "node:fs";
import path from "node:path";
import ConsentLink from "./ConsentLink";
import SocialIcon from "./SocialIcon";
import { SOCIAL_LINKS } from "@/lib/site";

function lastUpdated(): { iso: string; label: string } {
  let d = new Date();
  try {
    const meta = JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/notion/sync-metadata.json"), "utf8"));
    if (meta.generated_at) d = new Date(meta.generated_at);
  } catch { /* pas de snapshot Notion : date du build */ }
  return { iso: d.toISOString().slice(0, 10), label: d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) };
}

export default function SiteFooter() {
  const u = lastUpdated();
  return (
    <footer>
      <div className="wrap footer-row">
        <Link className="footer-logo" href="/">
          <span className="season-logo-pair">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="site-brand-logo" src="/img/brand/freeride-fanatics-summer.webp" alt="" width={28} height={28} />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="site-brand-logo season-winter-logo" src="/img/brand/freeride-fanatics-winter.webp" alt="" width={28} height={28} />
          </span>
          RIDERSFANATICS
        </Link>
        <ul className="footer-social" aria-label="RidersFanatics on social media">
          {SOCIAL_LINKS.map((s) => (
            <li key={s.id}>
              <a href={s.url} target="_blank" rel="noopener" aria-label={s.label} title={s.label}>
                <SocialIcon id={s.id} />
              </a>
            </li>
          ))}
        </ul>
        {/* Mêmes liens que le pied de page de la prod (Brands n'existe qu'en été). */}
        <nav className="footer-links" aria-label="Footer navigation">
          <Link href="/competitions">Competitions</Link>
          <Link href="/riders#grid">Riders</Link>
          <Link href="/brands" data-season-scope="summer">Brands</Link>
          <Link href="/equipment">Equipment</Link>
          <Link href="/contact">Contact</Link>
          <Link href="/privacy">Privacy</Link>
          <ConsentLink className="footer-consent-link" />
        </nav>
        <span className="footer-copy">&copy; {new Date().getFullYear()} RidersFanatics</span>
      </div>
      {/* Lien piège anti-scraping : invisible, interdit dans robots.txt (les bons robots ne le suivent pas). Une IP qui
          l'ouvre est bannie 24 h des fiches riders et de l'équipement (public/_guard.php). <a> simple : pas de préchargement. */}
      <a href="/hp/rider-archive" className="rf-hp" rel="nofollow" tabIndex={-1} aria-hidden="true">Rider archive</a>
      <div className="wrap footer-updated">Last updated <time dateTime={u.iso}>{u.label}</time></div>
    </footer>
  );
}
