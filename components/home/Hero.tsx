import Link from "next/link";
import RandomRider from "@/components/RandomRider";

const TICKER = [["Rider", "Profiles", "/riders"], ["Pro", "Setups", "/#equipment"], ["All", "Standings", "/standings"], ["Check", "Rankings", "/#rankings"], ["Equipment", "Details", "/#equipment"], ["Shop", "the Gear", "/#equipment"]] as const;

export default function Hero({ riderCount, slugs, winter }: { riderCount: number; slugs: string[]; winter: { ski: string[]; snowboard: string[]; count: number } }) {
  return (
    <section className="hero home-hero">
      <div className="season-panorama" aria-hidden="true">
        <div className="season-sun" />
        <div className="season-peak back"><div className="season-snow-cover" /></div>
        <div className="season-peak"><div className="season-snow-cover" /></div>
        <div className="season-peak front"><div className="season-snow-cover" /></div>
        <div className="season-ground" />
        {[[5, 0.6], [12, 0.72], [19, 0.84], [28, 0.96], [34, 1.08]].map(([x, s]) => (
          <div key={x} className="season-tree" style={{ "--tx": `${x}%`, "--ts": s } as React.CSSProperties} />
        ))}
      </div>
      <div className="season-shine" aria-hidden="true" />
      <div className="season-weather" aria-hidden="true" />
      <div className="wrap hero-inner">
        <div data-season-scope="summer">
          <div className="label">Professional racing · Riders · Equipment · Results</div>
          <h1>Their <em>exact</em> setup. Your next upgrade.</h1>
          <p className="sub">Track {riderCount} professional riders, explore their race setups and compare the equipment they trust across competitions.</p>
          <div className="hero-ctas">
            {/* Mêmes boutons que la prod : rider au hasard, puis toutes les compétitions. */}
            <RandomRider slugs={slugs} className="btn btn-solid" />
            <Link href="/competitions" className="btn">Explore competitions</Link>
          </div>
          <div className="ticker-wrap">
            <div className="ticker-track">
              {[0, 1].map((copy) => TICKER.map(([b, t, href]) => (
                <span key={`${copy}-${b}`} style={{ display: "contents" }}>
                  <Link href={href} aria-hidden={copy ? true : undefined} tabIndex={copy ? -1 : undefined}><b>{b}</b> {t}</Link>
                  <span className="dot" aria-hidden={copy ? true : undefined}>·</span>
                </span>
              )))}
            </div>
          </div>
        </div>
        <div className="season-winter-intro" data-season-scope="winter" hidden>
          {/* Même accueil hiver que la prod : nombre d'athlètes ski / snowboard et un rider au hasard par discipline. */}
          <div className="label">Professional freeride · Riders · Equipment · Results</div>
          <h1>Their <em>exact</em> setup. Your next line.</h1>
          <p className="sub">Track {winter.count} ski and snowboard athletes, explore their competition results and compare their documented equipment.</p>
          <div className="hero-ctas">
            <RandomRider slugs={winter.ski} className="btn btn-solid" label="Random skier" />
            <RandomRider slugs={winter.snowboard} className="btn" label="Random snowboarder" />
          </div>
        </div>
      </div>
    </section>
  );
}
