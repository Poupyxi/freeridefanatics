"use client";
import Link from "next/link";
import { useState } from "react";

const ITEMS: [string, React.ReactNode][] = [
  ["Where does this data come from?", "Every setup is tracked from official competition information, team press releases, manufacturer material and public sponsor listings. Each result remains attached to its competition and season."],
  ["Are the \"Shop\" links affiliate links?", "Yes — some product links on this site are affiliate links. We may earn a commission on qualifying purchases at no extra cost to you."],
  ["How often is the kit list updated?", "Results are updated during the season. Equipment is updated when a verifiable change is identified; the global update date does not mean every setup was independently rescanned after every race."],
  ["How are corrections handled?", <>Corrections are checked against a public source before publication. See our <Link href="/methodology">data methodology</Link> for the evidence required and current submission status.</>],
  ["Is Rider Fanatic the same as RidersFanatics?", <>Yes. Rider Fanatic, RiderFanatic and Riders Fanatics are common ways people search for <strong>RidersFanatics</strong>, our independent professional rider, equipment and race-results database.</>],
];

export default function Faq() {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <section className="section" id="faq">
      <div className="wrap">
        <div className="section-head"><div><div className="label">Questions</div><h2>FAQ</h2></div></div>
        <div className="faq">
          {ITEMS.map(([q, a], i) => (
            <div key={i} className={`faq-item${open === i ? " open" : ""}`}>
              <h3>
                <button className="faq-q" type="button" id={`faq-question-${i + 1}`} aria-expanded={open === i} aria-controls={`faq-answer-${i + 1}`} onClick={() => setOpen(open === i ? null : i)}>
                  <span><span className="faq-num">Q{i + 1}</span>{q}</span><span className="plus" aria-hidden="true">+</span>
                </button>
              </h3>
              <div className="faq-a" id={`faq-answer-${i + 1}`} role="region" aria-labelledby={`faq-question-${i + 1}`} hidden={open !== i} style={open === i ? { maxHeight: "none" } : undefined}><p>{a}</p></div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
