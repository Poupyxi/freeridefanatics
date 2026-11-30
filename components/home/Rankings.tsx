import Link from "next/link";
import type { StandingsView } from "@/lib/view/standings";

const pad = (n: number) => String(n).padStart(2, "0");

export default function Rankings({ view }: { view: StandingsView }) {
  const people = (title: string, rows: StandingsView["men"]) => (
    <div className="ranking-col">
      <div className="ranking-col-head"><h3>{title}</h3><span className="tag">Top 5</span></div>
      {rows.slice(0, 5).map((p) => (
        <a key={p.slug} className="ranking-row" href={`/riders/${p.slug}`}>
          <span className="ranking-rank">{pad(p.rank)}</span>
          <div className="id-block"><div className="name">{p.name}</div><div className="sub">{p.team}</div></div>
          <span className="pts">{p.total} pts</span>
        </a>
      ))}
    </div>
  );
  return (
    <section className="section home-rankings" id="rankings">
      <div className="wrap">
        <div className="section-head">
          <div><div className="label">General ranking · Season {view.season}</div><h2>UCI Downhill World Cup</h2></div>
          <Link className="see-all" href="/standings">View all competition standings →</Link>
        </div>
        <div className="rankings-grid">
          <div className="ranking-col">
            <div className="ranking-col-head"><h3>Team Ranking</h3><span className="tag">Top 5</span></div>
            {view.teams.slice(0, 5).map((t) => (
              <div key={t.team} className="ranking-row">
                <span className="ranking-rank">{pad(t.rank)}</span>
                <div className="id-block">
                  <div className="name">{t.team}</div>
                  <div className="sub">{t.riders.slice(0, 3).map((r) => r.name).join(", ")}{t.riders.length > 3 ? ` +${t.riders.length - 3}` : ""}</div>
                </div>
                <span className="pts">{t.total} pts</span>
              </div>
            ))}
          </div>
          {people("Men Ranking", view.men)}
          {people("Women Ranking", view.women)}
        </div>
      </div>
    </section>
  );
}
