import Newsletter from "@/components/Newsletter";

const WAVES: [string, number, number][] = [
  ["M-50,140 C130,105 280,165 450,135 C610,105 740,150 910,120 C1040,100 1160,125 1290,110", 0.06, 1.2],
  ["M-50,190 C140,155 290,215 460,185 C620,155 750,200 920,170 C1050,150 1170,175 1290,160", 0.07, 1.3],
  ["M0,240 C150,205 300,265 470,235 C630,205 760,250 930,220 C1060,200 1170,225 1240,215", 0.08, 1.3],
  ["M0,300 C150,260 300,340 460,310 C620,280 720,220 900,250 C1050,275 1150,240 1240,260", 0.10, 1.5],
  ["M0,340 C160,310 320,380 480,350 C640,320 760,270 940,300 C1080,320 1160,290 1240,310", 0.09, 1.5],
  ["M0,380 C170,350 330,410 500,390 C660,370 780,330 960,350 C1100,365 1170,340 1240,355", 0.07, 1.5],
  ["M-50,410 C160,385 310,420 490,400 C660,380 790,405 960,390 C1090,378 1180,395 1240,388", 0.06, 1.3],
];

export default function CtaDark() {
  return (
    <section className="cta-dark">
      <svg className="waves" viewBox="0 0 1240 420" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        {WAVES.map(([d, o, w], i) => <path key={i} d={d} fill="none" stroke="#ffffff" strokeOpacity={o} strokeWidth={w} />)}
      </svg>
      <div className="wrap cta-inner">
        <div className="cta-copy">
          <div className="label">RidersFanatics newsletter</div>
          <h2>Race updates. No noise.</h2>
          <p className="sub" data-season-scope="summer">The useful changes from the downhill paddock, sent only when there is something worth sharing.</p>
          <p className="sub" data-season-scope="winter" hidden>The useful changes from ski and snowboard freeride, sent only when there is something worth sharing.</p>
          <ul className="newsletter-benefits" aria-label="Newsletter content">
            <li>Race results</li><li>Pro setup updates</li><li>New equipment</li>
          </ul>
        </div>
        <div className="cta-signup"><Newsletter /></div>
      </div>
    </section>
  );
}
