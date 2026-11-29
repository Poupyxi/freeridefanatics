import Link from "next/link";

export default function Explore() {
  return (
    <section className="season-explore" aria-labelledby="season-explore-title">
      <div className="wrap">
        <div className="season-explore-heading">
          <h2 id="season-explore-title">Explore</h2>
          <span id="season-appearance-status" role="status" aria-live="polite">Summer</span>
        </div>
        <nav className="season-destinations" aria-label="Explore Bike Downhill" data-season-scope="summer">
          <Link href="/competitions"><span>Competitions</span><span aria-hidden="true">↗</span></Link>
          <Link href="/riders"><span>Riders</span><span aria-hidden="true">↗</span></Link>
          <Link href="/equipment"><span>Equipment</span><span aria-hidden="true">↗</span></Link>
        </nav>
        <div className="season-destinations season-winter-destinations" aria-label="Explore winter disciplines" data-season-scope="winter" hidden>
          <article id="winter-ski" className="season-discipline-card"><span>Ski</span><strong>0 riders</strong><small>Dedicated pages coming soon</small></article>
          <article id="winter-snowboard" className="season-discipline-card"><span>Snowboard</span><strong>0 riders</strong><small>Dedicated pages coming soon</small></article>
        </div>
      </div>
    </section>
  );
}
