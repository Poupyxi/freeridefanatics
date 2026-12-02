"use client";
import type { ReactNode } from "react";
import { spaClick } from "@/lib/spa-nav";
import type { CompetitionView } from "@/lib/data/competition-view";

export type Tab = "overview" | "standings" | "rounds";

/** Lien interne : vrai <a> (robots, nouvel onglet) ; le clic simple ne recharge pas la page. */
export const L = ({ href, children, ...rest }: { href: string; children: ReactNode } & Omit<React.ComponentProps<"a">, "href">) => (
  <a href={href} onClick={spaClick(href)} {...rest}>{children}</a>
);

export function Crumbs({ c, last, hub }: { c?: CompetitionView; last: string; hub?: boolean }) {
  return (
    <div className="wrap">
      <nav className="breadcrumbs" aria-label="Breadcrumb">
        <a href="/">Home</a><span aria-hidden="true">/</span>
        {hub ? <span aria-current="page">Competitions</span> : <L href="/competitions">Competitions</L>}
        {c && (<><span aria-hidden="true">/</span>{last === c.name ? <span aria-current="page">{c.name}</span> : <L href={`/competitions/${c.id}`}>{c.name}</L>}</>)}
        {c && last !== c.name && (<><span aria-hidden="true">/</span><span aria-current="page">{last}</span></>)}
      </nav>
    </div>
  );
}

export function SubNav({ c, tab }: { c: CompetitionView; tab: Tab }) {
  const cur = (t: Tab) => (tab === t ? "page" : undefined);
  return (
    <nav className="competition-subnav" aria-label="Competition navigation">
      <div className="wrap">
        <L href={`/competitions/${c.id}`} aria-current={cur("overview")}>Overview</L>
        <L href={`/competitions/${c.id}/standings`} aria-current={cur("standings")}>Standings</L>
        {tab === "overview" ? <a href="#events">Events</a> : <L href={`/competitions/${c.id}#events`} aria-current={cur("rounds")}>Rounds</L>}
        <a href="/riders">Riders</a>
        <a href="/equipment">Equipment</a>
      </div>
    </nav>
  );
}

export const pad2 = (n: number) => String(n).padStart(2, "0");
