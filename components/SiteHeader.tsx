"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import type { NavYear } from "@/lib/nav";
import SeasonSwitch, { useSeason } from "./SeasonSwitch";

/** En-tête d'origine : logo, menus déroulants, masquage au scroll, menu mobile. */
export default function SiteHeader({ years }: { years: NavYear[]; riderCount?: number }) {
  const [open, setOpen] = useState(false);
  const header = useRef<HTMLElement>(null);
  const pathname = usePathname();

  useEffect(() => {
    let last = Math.max(0, window.scrollY), ticking = false;
    const update = () => {
      const y = Math.max(0, window.scrollY), d = y - last, h = header.current;
      if (h) {
        h.classList.toggle("scrolled", y > 8);
        if (y <= 8 || h.querySelector("nav.links.open")) h.classList.remove("nav-hidden");
        else if (d > 6) h.classList.add("nav-hidden");
        else if (d < -6) h.classList.remove("nav-hidden");
      }
      last = y; ticking = false;
    };
    const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } };
    window.addEventListener("scroll", onScroll, { passive: true });
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("scroll", onScroll); document.removeEventListener("keydown", onKey); };
  }, []);

  const close = () => setOpen(false);
  // Le menu Competitions suit la bascule été/hiver (vélo en été, ski et snowboard en hiver).
  const season = useSeason();
  const menu = years.map((y) => ({ year: y.year, count: season === "winter" ? y.winter : y.summer })).filter((y) => y.count > 0);
  // La bascule été/hiver pilote l'accueil et la liste des compétitions.
  const clean = pathname.replace(/(\.html|\/)$/, "");
  // Pages qui suivent la bascule été/hiver : liste des compétitions et liste des riders.
  const isHub = clean === "/competitions" || clean === "/riders";
  const active = (p: string) => (pathname === p || pathname.startsWith(p + "/") ? "active" : undefined);

  return (
    <header ref={header} className={isHub ? "seasonal-home" : undefined}>
      <div className="wrap nav-row">
        <Link className="logo" href="/" onClick={close}>
          <span className="season-logo-pair">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="site-brand-logo" src="/img/brand/freeride-fanatics-summer.webp" alt="" width={48} height={48} />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="site-brand-logo season-winter-logo" src="/img/brand/freeride-fanatics-winter.webp" alt="" width={48} height={48} />
          </span>
          RIDERSFANATICS
        </Link>
        <nav className={`links${open ? " open" : ""}`} id="primary-navigation" aria-label="Primary navigation">
          <div className="nav-item has-dropdown competition-nav">
            <Link href="/competitions" className={active("/competitions")} onClick={close}>Competitions <span className="caret">&#9662;</span></Link>
            {menu.length > 0 && (
              <div className="dropdown">
                <div className="dropdown-inner">
                  {menu.map((y) => (
                    <Link key={y.year} href={`/competitions?year=${y.year}`} onClick={close}>
                      <strong>{y.year}</strong><small>{y.count} {y.count === 1 ? "competition" : "competitions"}</small>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
          <div className="nav-item has-dropdown">
            <Link href="/riders" className={active("/riders")} onClick={close}>Riders <span className="caret">&#9662;</span></Link>
            <div className="dropdown"><div className="dropdown-inner">
              <Link href="/riders?filter=men" onClick={close}>Men</Link>
              <Link href="/riders?filter=women" onClick={close}>Women</Link>
            </div></div>
          </div>
          <Link href="/equipment" className={active("/equipment")} onClick={close}>Equipment</Link>
        </nav>
        <div className="nav-icons">
          {(pathname === "/" || isHub) && <SeasonSwitch />}
          <button className="nav-toggle" type="button" aria-label={open ? "Close navigation menu" : "Open navigation menu"} aria-expanded={open} aria-controls="primary-navigation" onClick={() => setOpen((o) => !o)}>
            <span /><span /><span />
          </button>
        </div>
      </div>
    </header>
  );
}
