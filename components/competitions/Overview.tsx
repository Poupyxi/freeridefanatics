"use client";
import type { CompetitionView } from "@/lib/data/competition-view";
import { Crumbs, L, SubNav } from "./parts";
import EventsBanner from "./EventsBanner";

export default function Overview({ c }: { c: CompetitionView }) {
  const o = c.overview;
  return (
    <>
      <section className="competition-detail-hero">
        <div className={c.logo ? "wrap competition-hero-with-logo" : "wrap"}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {c.logo && <div className="competition-season-logo"><img src={c.logo.src} alt={c.logo.name} /></div>}
          <div>
            <div className="label">{c.sport} · {c.discipline} · {c.season}</div>
            <h1>{c.name}</h1>
            <p>One season hub for the riders, championship standings and equipment records currently connected in the RidersFanatics database.</p>
            <div className="hero-ctas"><L className="btn btn-solid" href={`/competitions/${c.id}/standings`}>View standings</L><a className="btn" href="/riders">Explore riders</a></div>
          </div>
        </div>
      </section>
      {c.id === "uci-mtb-world-cup-dh-2026" && <EventsBanner c={c} />}
      <SubNav c={c} tab="overview" />
      <Crumbs c={c} last={c.name} />
      <section className="section competition-overview" id="overview">
        <div className="wrap">
          <div className="competition-overview-grid">
            <div className="competition-summary">
              <div className="label">Dataset status</div>
              <h2>Season at a glance.</h2>
              <p>The standings currently connect {o.ridersScored} riders from {o.teams} teams across {o.events} completed events. Results and equipment are kept distinct: a race result can update without implying that every rider setup was rescanned that weekend.</p>
              <dl>
                <div><dt>Events recorded</dt><dd>{o.events}</dd></div>
                <div><dt>Riders scored</dt><dd>{o.ridersScored}</dd></div>
                <div><dt>Categories</dt><dd>Men &amp; Women Elite</dd></div>
              </dl>
            </div>
            <div className="competition-leaders">
              <div className="label">Current leaders</div>
              {o.leaders.men && <a href={`/riders/${o.leaders.men.slug}`}><span>Men leader</span><strong>{o.leaders.men.name}</strong><small>{o.leaders.men.points} points</small></a>}
              {o.leaders.women && <a href={`/riders/${o.leaders.women.slug}`}><span>Women leader</span><strong>{o.leaders.women.name}</strong><small>{o.leaders.women.points} points</small></a>}
            </div>
          </div>
        </div>
      </section>
      <section className="section competition-links" id="rounds">
        <div className="wrap">
          <div className="competition-link-grid">
            <L href={`/competitions/${c.id}/standings`}><span>01</span><strong>Standings</strong><small>Men, women and teams</small></L>
            <a href="/riders"><span>02</span><strong>Riders</strong><small>Profiles, results and setups</small></a>
            <a href="/equipment"><span>03</span><strong>Equipment</strong><small>Products ranked in context</small></a>
            <a href="/methodology"><span>04</span><strong>Methodology</strong><small>Sources and limitations</small></a>
          </div>
        </div>
      </section>
    </>
  );
}
