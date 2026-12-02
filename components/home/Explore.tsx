export default function Explore() {
  return (
    <section className="season-explore" aria-labelledby="season-explore-title" data-season-scope="winter" hidden>
      <div className="wrap">
        <div className="season-explore-heading">
          <h2 id="season-explore-title">Explore</h2>
          <span id="season-appearance-status" role="status" aria-live="polite">Summer</span>
        </div>
        {/* Liens de la prod : compétitions, riders et équipement ski / snowboard (pages en mode hiver). */}
        <nav className="season-destinations" aria-label="Explore Ski and Snowboard">
          <a href="/competitions"><span>Competitions</span><span aria-hidden="true">↗</span></a>
          <a href="/riders#grid"><span>Riders</span><span aria-hidden="true">↗</span></a>
          <a href="/equipment"><span>Equipment</span><span aria-hidden="true">↗</span></a>
        </nav>
      </div>
    </section>
  );
}
