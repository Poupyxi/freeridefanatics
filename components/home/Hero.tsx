import Link from "next/link";
import RandomRider from "@/components/RandomRider";

const TICKER = [["Rider", "Profiles", "/riders"], ["Pro", "Setups", "/#equipment"], ["All", "Standings", "/standings"], ["Check", "Rankings", "/#rankings"], ["Equipment", "Details", "/#equipment"], ["Shop", "the Gear", "/#equipment"]] as const;

export default function Hero({ riderCount, slugs }: { riderCount: number; slugs: string[] }) {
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
            <Link href="/riders" className="btn btn-solid">Explore riders</Link>
            <RandomRider slugs={slugs} className="btn" />
            <Link href="/compare" className="home-text-link">Compare equipment <span aria-hidden="true">→</span></Link>
            <Link href="/#faq" className="home-text-link">Read the FAQ <span aria-hidden="true">↓</span></Link>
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
          <div className="label">Winter · Ski · Snowboard</div>
          <h1>Freeride lives beyond one season.</h1>
          <p className="sub">Explore the winter athletes we track: 0 ski riders and 0 snowboard riders. Bike Downhill content stays in Summer.</p>
          <div className="hero-ctas"><a href="#winter-ski" className="btn btn-solid">Explore ski</a><a href="#winter-snowboard" className="btn">Explore snowboard</a></div>
        </div>
      </div>
    </section>
  );
}
