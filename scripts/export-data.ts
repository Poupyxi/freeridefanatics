// Publie les données lues à l'exécution par les pages : un JSON par rider + un index + les chemins du sitemap.
//   node --conditions react-server --import tsx scripts/export-data.ts [dossier de sortie]
// Sortie par défaut : out/data. Aucune page n'est générée : ajouter un rider dans Notion = un JSON de plus.
import fs from "node:fs";
import path from "node:path";
import { getAllRiders, getRiders, totalPoints } from "../lib/data/riders";
import { hasDiscipline, type Discipline } from "../lib/domain/disciplines";
import { getCompetitions, getRoundResults, getRounds } from "../lib/domain/competitions";
import { standingsView } from "../lib/view/standings";
import { canonicalProduct, categorySlug, equipmentImage, getCategories, prettifyCategory } from "../lib/domain/equipment";
import { normText } from "../lib/domain/text";
import { fixHeading, fixRepeatedYear, roundTitle } from "../lib/domain/seo-title";
import { palmares } from "../lib/domain/palmares";
import { currentTeam, teamBikes } from "../lib/domain/team-bike";
import { teamLogo } from "../lib/domain/team-logo";
import { genderOf } from "../lib/domain/ladders";
import { STAGES, compareRound, countsAsStart, hasPoints, historyPlace, resultStage, resultStatus, roundSortKey, stageSummary, timeValue, type Stage } from "../lib/domain/results";
import { imageSet } from "../lib/images";
import { SITE_URL } from "../lib/site";
import { staticPage } from "../lib/data/static-pages";
import type { BannerPart, EquipGroupView, EquipItemView, RiderIndex, RiderView } from "../lib/data/rider-view";
import type { SitemapEntry, SitemapSection } from "../lib/data/sitemap";
import type { CompetitionCard, CompetitionIndex, CompetitionView, RoundResultRow, RoundResults, RoundTeamRow, StageView, YearShare } from "../lib/data/competition-view";

const out = path.resolve(process.argv[2] ?? "out/data");
const ridersDir = path.join(out, "riders");
fs.rmSync(ridersDir, { recursive: true, force: true });
fs.mkdirSync(ridersDir, { recursive: true });

const riders = getRiders();
// Riders hiver (ski, snowboard) sans discipline VTT : fiche et place dans la liste en mode hiver, comme /winter/riders en prod.
const winterRiders = getAllRiders().filter((r) => !hasDiscipline(r, "bike") && (hasDiscipline(r, "ski") || hasDiscipline(r, "snowboard")));
const disciplinesOf = (r: (typeof riders)[number]): Discipline[] => (["bike", "ski", "snowboard"] as const).filter((d) => hasDiscipline(r, d));
const write = (file: string, data: unknown) => fs.writeFileSync(file, JSON.stringify(data));

const ordinal = (n: number) => { const t = ["th", "st", "nd", "rd"], v = n % 100; return n + (t[(v - 20) % 10] || t[v] || t[0]); };
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const initialsOf = (name: string) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
const mainModel = (d: string | null) => (d ?? "").split(";")[0].trim();

// Groupes d'équipement de la fiche rider (EQUIP_GROUP_MAP / ORDER dans build.py)
const GROUP_OF: Record<string, EquipGroupView["icon"]> = {
  Frame: "Chassis", Fork: "Chassis", RearShock: "Chassis",
  Handlebar: "Cockpit", Saddle: "Cockpit", DropperPost: "Cockpit", SeatClamp: "Cockpit", GRIP: "Cockpit", Stem: "Cockpit", Spacer: "Cockpit",
  Crankset: "Drivetrain", Derailleur: "Drivetrain", BrakeLever: "Drivetrain", Disk: "Drivetrain", CHAIN: "Drivetrain",
  Wheels: "Wheels & Tyres", Hub: "Wheels & Tyres", Tires: "Wheels & Tyres", Pedals: "Wheels & Tyres",
  Helmet: "Protection", Protection: "Protection", Goggles: "Protection", Shoes: "Protection",
};
const GROUP_ORDER: EquipGroupView["icon"][] = ["Chassis", "Cockpit", "Drivetrain", "Wheels & Tyres", "Protection"];

const compByName = new Map(getCompetitions().map((c) => [c.name, c]));
const roundSlugs = new Map(getCompetitions().map((c) => [c.id, new Map(getRounds(c).map((x) => [x.event, x.slug]))]));
const history = (r: (typeof riders)[number]) => r.competition_history;
const places = (r: (typeof riders)[number]) => history(r).filter((h) => h.place).map((h) => h.place!).sort((a, b) => a - b);
/** Classement de saison : points, countback des places, derniers points, nom (season_rank_key). */
const rankKey = (a: (typeof riders)[number], b: (typeof riders)[number]) => {
  const d = totalPoints(b) - totalPoints(a);
  if (d) return d;
  const pa = places(a), pb = places(b);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) { const x = pa[i] ?? Infinity, y = pb[i] ?? Infinity; if (x !== y) return x - y; }
  const last = (r: (typeof riders)[number]) => [...history(r)].reverse().find((h) => h.points)?.points ?? 0;
  return last(b) - last(a) || a.display_name.localeCompare(b.display_name);
};
const byGender = (g: string) => riders.filter((r) => genderOf(r.gender_category) === g).sort(rankKey);
const field = { men: byGender("men"), women: byGender("women") };
const winterField = {
  men: winterRiders.filter((r) => genderOf(r.gender_category) === "men").sort((a, b) => a.display_name.localeCompare(b.display_name)),
  women: winterRiders.filter((r) => genderOf(r.gender_category) === "women").sort((a, b) => a.display_name.localeCompare(b.display_name)),
};


// Diagnostic publié dans le log de déploiement : teams et vélos de team trouvés.
// Titres et descriptions Google des fiches VTT de la prod (pipeline : static-pages/rider-seo.json).
const riderSeo: Record<string, { title: string; description: string }> = (() => {
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/notion/static-pages/rider-seo.json"), "utf8")); } catch { return {}; }
})();
const diag = { winterPages: 0, riders: 0, withTeam: 0, withHistory: 0, noEquipment: 0, noEquipmentWithTeam: 0, teamBike: 0, unmatched: new Set<string>(), noLogo: new Set<string>() };

for (const r of [...riders, ...winterRiders]) {
  const discipline = disciplinesOf(r)[0] ?? "bike";
  const gender = genderOf(r.gender_category);
  const points = totalPoints(r);
  const season = Math.max(...history(r).map((h) => h.year), r.season ?? new Date().getFullYear());
  const hero = imageSet(`/img/riders-action/${r.slug}.webp`, 900, 900, true);
  const photo = imageSet(`/img/riders/${r.slug}.webp`, 400, 400, true);
  const handle = (r.instagram ?? "").replace(/^@/, "");
  const achievements = palmares(r.bio, r.competition_history);

  // Équipement : bannière (cadre, fourche, amortisseur avec photo) puis groupes
  const items = r.equipment.map((e) => {
    const parts = (e.model_detail ?? "").split(";").map((x) => x.trim()).filter(Boolean);
    return {
      raw: e,
      view: {
        category: prettifyCategory(e.category), categorySlug: categorySlug(e.category),
        title: [e.brand, parts[0]].filter(Boolean).join(" ") || "—",
        detail: parts.slice(1).join(" · "),
        image: equipmentImage(e.category, e.brand, e.model_detail, r.slug, r.display_name),
        details: e.affiliate_link, amazon: e.amazon_link,
      } as EquipItemView,
    };
  });
  const bannerOf = (slot: BannerPart["slot"], category: string): { part: BannerPart; item: (typeof items)[number] } | null => {
    const item = items.find((i) => i.raw.category === category && i.view.image);
    if (!item) return null;
    // Animation du cadre : contour qui se dessine, croquis, puis photo (fichiers produits par import_images.py).
    const stem = item.view.image!.src.replace(/\?.*$/, "").replace(/^.*\//, "").replace(/\.[a-z]+$/i, "");
    const sketch = `/img/equipment/reveal/${stem}-sketch.png`, draw = `/img/equipment/reveal/${stem}-draw.svg`;
    const reveal = slot === "frame" && fs.existsSync(path.join("public", sketch)) && fs.existsSync(path.join("public", draw))
      ? { sketch: imageSet(sketch, 600, 450, true)?.src ?? sketch, draw } : undefined;
    return { part: { slot, category: item.view.category, title: item.view.title, image: item.view.image!, href: item.view.details, reveal }, item };
  };
  const frame = bannerOf("frame", "Frame");
  const banner = frame ? [bannerOf("shock", "RearShock"), frame, bannerOf("fork", "Fork")].filter((b): b is NonNullable<typeof b> => !!b) : [];
  const hidden = new Set(banner.map((b) => b.item));
  const buckets = new Map<EquipGroupView["icon"], EquipItemView[]>();
  const other: EquipItemView[] = [];
  for (const it of items) {
    if (hidden.has(it)) continue;
    const g = GROUP_OF[it.raw.category];
    if (g) buckets.set(g, [...(buckets.get(g) ?? []), it.view]); else other.push(it.view);
  }
  const groups: EquipGroupView[] = GROUP_ORDER.filter((g) => buckets.has(g)).map((g) => ({ name: g, icon: g, items: buckets.get(g)! }));
  if (other.length) groups.push({ name: "Additional Kit", icon: "Other", items: other });

  const catLabel = gender === "men" ? "Men Elite" : "Women Elite";
  const rows = history(r).map((h) => {
    const comp = compByName.get(h.category);
    const roundSlug = comp ? roundSlugs.get(comp.id)?.get(h.event) : undefined;
    const p = historyPlace(h, gender);
    return {
      year: h.year, event: h.event, href: comp && roundSlug ? `/competitions/${comp.id}/rounds/${roundSlug}` : null,
      q: stageSummary(h, "Qualifier", gender), f: stageSummary(h, "Final", gender), points: h.points, competition: h.category,
      cls: p != null && p <= 3 ? `podium p${p}` : "",
    };
  });
  // Onglets de résultats : la Coupe du monde UCI d'abord (onglet ouvert par défaut), puis les autres compétitions.
  const isUci = (name: string) => /\buci\b/i.test(name);
  const comps = [...new Set(rows.map((x) => x.competition))]
    .sort((a, b) => Number(isUci(b)) - Number(isUci(a)))
    .map((name) => ({ name, count: rows.filter((x) => x.competition === name).length }));
  const related = (discipline === "bike" ? field : winterField)[gender].filter((x) => x !== r).slice(0, 4).map((x) => ({ slug: x.slug, name: x.display_name, team: currentTeam(x), points: totalPoints(x) }));

  const team = currentTeam(r);
  const bikes = discipline === "bike" ? teamBikes(r, season) : [];
  if (discipline === "bike") {
    diag.riders++;
    if (team) diag.withTeam++;
    if (r.team_history?.length) diag.withHistory++;
    if (!r.equipment.length) {
      diag.noEquipment++;
      if (team) { diag.noEquipmentWithTeam++; if (bikes.length) diag.teamBike++; else diag.unmatched.add(team); }
    }
    if (team && !teamLogo(team)) diag.noLogo.add(team);
  }
  const description = `${r.display_name}${team ? ` (${team})` : ""}: full race setup, results and ${points} points.`;
  const view: RiderView = {
    discipline,
    slug: r.slug, name: r.display_name, team, teamLogo: teamLogo(team), country: r.country, gender, category: catLabel, points,
    hometown: r.hometown ?? null, age: r.age ?? null, born: r.date_of_birth ?? null,
    instagram: handle ? { handle: `@${handle}`, url: `https://instagram.com/${handle}` } : null,
    achievements, photo, hero, initials: initialsOf(r.display_name),
    banner: banner.map((b) => b.part), groups,
    teamBikes: bikes,
    flat: items.map((i) => ({ category: i.view.category, label: i.view.title })),
    season,
    results: { rows, competitions: comps }, related,
    seo: {
      title: `${r.display_name} — ${discipline === "bike" ? "Bike" : discipline === "ski" ? "Ski" : "Snowboard"} Setup & Kit`, description, image: (hero ?? photo)?.src ?? "/img/og-default.png",
      ld: {
        "@context": "https://schema.org", "@type": "ProfilePage",
        mainEntity: {
          "@type": "Person", name: r.display_name, nationality: r.country,
          ...(handle && { sameAs: [`https://instagram.com/${handle}`] }),
          ...(team && { affiliation: { "@type": "SportsTeam", name: team } }),
        },
      },
    },
  };
  // Ski / snowboard : la fiche de la prod (équipement winter, titre et description SEO) quand elle est exportée.
  const prodSeo = discipline === "bike" ? riderSeo[r.slug] : undefined;
  if (prodSeo?.title) {
    const suffixed = /\s*\|\s*RidersFanatics\s*$/.test(prodSeo.title);
    view.seo.title = prodSeo.title.replace(/\s*\|\s*RidersFanatics\s*$/, "");
    view.seo.absolute = !suffixed;
    if (prodSeo.description) view.seo.description = prodSeo.description;
  }
  const winterPage = discipline === "bike" ? null : staticPage(`winter-riders/${r.slug}`);
  if (winterPage) {
    // Nouveau gabarit (vitrine + setup en lignes) quand l'export fournit le setup structuré, sinon le HTML de la prod.
    if (winterPage.setup) view.winter = winterPage.setup; else view.prodHtml = winterPage.html;
    view.seo.title = winterPage.title.replace(/\s*\|\s*RidersFanatics\s*$/, "") || view.seo.title;
    view.seo.description = winterPage.description || view.seo.description;
    diag.winterPages++;
  }
  write(path.join(ridersDir, `${r.slug}.json`), view);
}

const index: RiderIndex = {
  generatedAt: new Date().toISOString(),
  riders: [...riders, ...winterRiders].map((r) => ({
    discipline: disciplinesOf(r)[0] ?? "bike",
    disciplines: disciplinesOf(r),
    slug: r.slug, name: r.display_name, team: currentTeam(r), country: r.country, countryCode: r.country_code ?? null,
    gender: genderOf(r.gender_category), category: genderOf(r.gender_category) === "men" ? "Men Elite" : "Women Elite",
    points: totalPoints(r), photo: imageSet(`/img/riders/${r.slug}.webp`, 400, 400, true), initials: initialsOf(r.display_name),
  })),
};
write(path.join(ridersDir, "index.json"), index);

// Réserve du bloc de 3 cartes en bas de page (promo-pool.js de la prod) : riders tirés au hasard
// dans la discipline de la page (rider affiché, ou saison choisie) et une pièce de leur matériel.
write(path.join(out, "promo-pool.json"), {
  riders: [...riders, ...winterRiders].map((r) => {
    const seen = new Set<string>();
    const equipment = r.equipment.flatMap((e) => {
      const model = (e.model_detail ?? "").split(";")[0].trim();
      if (!e.category || !model) return [];
      const [brand, m] = canonicalProduct(e.category, e.brand, model);
      const key = `${e.category}|${normText(brand)}|${normText(m)}`;
      if (seen.has(key)) return [];
      seen.add(key);
      return [{ key, category: prettifyCategory(e.category), name: [brand, m].filter(Boolean).join(" "), photo: equipmentImage(e.category, e.brand, e.model_detail, r.slug, r.display_name)?.src ?? null, href: `/equipment/${categorySlug(e.category)}` }];
    });
    return {
      slug: r.slug, name: r.display_name, team: currentTeam(r) || "Independent rider", gender: genderOf(r.gender_category),
      disciplines: disciplinesOf(r), photo: imageSet(`/img/riders/${r.slug}.webp`, 400, 400, true)?.src ?? null, equipment,
    };
  }),
});

/** title_with_site de build.py : première variante qui tient en 75 caractères avec « | RidersFanatics ». */
const pick = (variants: string[]) => variants.find((v) => `${v} | RidersFanatics`.length <= 75) ?? variants[variants.length - 1];
const fitMeta = (d: string) => (d.length <= 160 ? d : `${d.slice(0, 157).replace(/\s+\S*$/, "")}…`);

type ProdPage = { title: string; description: string; html: string };
type ProdPages = { ics?: string; pages: NonNullable<CompetitionView["pages"]>; card?: CompetitionCard };
/** Partage d'une saison entière depuis le hub (pipeline : static-pages/year-share.json, rempli en préprod seulement). */
const yearShare = (): YearShare | null => {
  try {
    const data = JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/notion/static-pages/year-share.json"), "utf8")) as YearShare;
    return Object.keys(data).length ? data : null;
  } catch { return null; }
};
const prodPages = (id: string): ProdPages | null => {
  const file = path.join(process.cwd(), "data/notion/competition-pages", `${id}.json`);
  return fs.existsSync(file) ? (JSON.parse(fs.readFileSync(file, "utf8")) as ProdPages) : null;
};

// Compétitions : un JSON par compétition (aperçu, classements et résultats de chaque manche).
const compsDir = path.join(out, "competitions");
fs.rmSync(compsDir, { recursive: true, force: true });
fs.mkdirSync(compsDir, { recursive: true });
const competitions = getCompetitions();
const seoTitles: { page: string; title: string }[] = [];
for (const c of competitions) {
  const rounds = getRounds(c);
  type Entry = ReturnType<typeof getRoundResults>[number];
  const label = (ph: { result?: string | null; place?: number | null }, g: "men" | "women") => String(ph.result || (historyPlace(ph, g) != null ? ordinal(historyPlace(ph, g)!) : "") || "—");
  const stageRows = (entries: Entry[], g: "men" | "women", stage: Stage): RoundResultRow[] =>
    entries
      .flatMap(({ rider, row }) => { const ph = resultStage(row, stage); return ph ? [{ rider, ph }] : []; })
      .sort((a, b) => compareRound(roundSortKey(historyPlace(a.ph, g), resultStatus(a.ph), a.ph.points ?? null, a.rider.display_name), roundSortKey(historyPlace(b.ph, g), resultStatus(b.ph), b.ph.points ?? null, b.rider.display_name)))
      .map(({ rider, ph }) => ({ slug: rider.slug, name: rider.display_name, team: rider.team, nation: rider.country_code ?? rider.country ?? "—", result: label(ph, g), time: timeValue(ph) || null, points: hasPoints(ph) ? ph.points! : null }));
  const teamRows = (all: Entry[], stage: Stage): RoundTeamRow[] => {
    const map = new Map<string, { points: number; riders: string[] }>();
    for (const { rider, row } of all) {
      if (!countsAsStart(row) || !(rider.team ?? "").trim() || /^privateer$/i.test(rider.team!.trim())) continue;
      const ph = resultStage(row, stage);
      if (!ph || !countsAsStart(ph)) continue;
      const e = map.get(rider.team!.trim()) ?? { points: 0, riders: [] };
      e.points += ph.points ?? 0; e.riders.push(rider.display_name); map.set(rider.team!.trim(), e);
    }
    const showPoints = [...map.values()].some((v) => v.points > 0);
    return [...map.entries()].sort((a, b) => b[1].points - a[1].points || a[0].toLowerCase().localeCompare(b[0].toLowerCase()))
      .map(([team, v], i) => ({ rank: i + 1, team, riders: v.riders, count: v.riders.length, points: showPoints ? v.points : null }));
  };
  const roundResults = (round: (typeof rounds)[number]): RoundResults => {
    const men = getRoundResults(c, round, "men"), women = getRoundResults(c, round, "women"), all = [...men, ...women];
    const available = STAGES.filter((st) => all.some((e) => resultStage(e.row, st) !== null));
    const stages: Stage[] = available.length ? available : ["Final"];
    const teamEntries = all.filter((e) => countsAsStart(e.row) && (e.rider.team ?? "").trim() && !/^privateer$/i.test(e.rider.team!.trim()));
    const showTeams = all.length > 0 && teamEntries.length * 2 >= all.length;
    const byStage = Object.fromEntries(stages.map((st): [Stage, StageView] => [st, { men: stageRows(men, "men", st), women: stageRows(women, "women", st), teams: showTeams ? teamRows(all, st) : [] }]));
    return { stages, byStage, counts: { men: men.length, women: women.length } };
  };
  const winner = (g: "men" | "women", round: (typeof rounds)[number]) => {
    const w = getRoundResults(c, round, g).find((x) => historyPlace(x.row, g) != null);
    return w ? { slug: w.rider.slug, name: w.rider.display_name, result: String(w.row.result || ordinal(historyPlace(w.row, g)!) || "1st") } : null;
  };
  const sv = standingsView(c);
  const leader = (r: (typeof sv.men)[number] | undefined) => (r ? { slug: r.slug, name: r.name, points: r.total } : null);
  const view: CompetitionView = {
    id: c.id, name: c.name, shortName: c.shortName, sport: c.sport, discipline: c.discipline, season: c.season, logo: c.logo,
    rounds: rounds.map((r) => ({ slug: r.slug, name: r.name, event: r.event, place: r.place, month: r.month, index: r.index, winners: { men: winner("men", r), women: winner("women", r) } })),
    overview: { events: rounds.length, ridersScored: sv.men.length + sv.women.length, teams: sv.teams.length, leaders: { men: leader(sv.men[0]), women: leader(sv.women[0]) } },
    standings: sv,
    results: Object.fromEntries(rounds.map((r) => [r.slug, roundResults(r)])),
    seo: {
      overview: { title: pick([`${c.name}: Results & Standings`, `${c.name}: Standings`, `${c.name}: Results`]), description: fitMeta(`Explore the ${c.name} results, standings, riders and equipment setups on RidersFanatics.`) },
      standings: { title: pick([`${c.name}: Standings & Rankings`, `${c.name}: Standings`, `${c.name}: Rider Rankings`]), description: fitMeta(`Explore ${c.name} standings and rider rankings. Compare points, positions and recorded results on RidersFanatics.`) },
      ...Object.fromEntries(rounds.map((r) => {
        // Notion écrit souvent l'année dans les noms (« Leogang - 2026 ») : on la retire avant d'ajouter la saison une seule fois.
        const noYear = (v: string) => v.replace(/\s*[-–]?\s*\b20\d{2}\b\s*$/, "");
        const series = noYear(c.name);
        const event = noYear(r.event);
        const label = `${series} – ${event} ${c.season}`;
        return [`round:${r.slug}`, {
          title: pick([`${label}: Results & Rankings`, `${series} ${noYear(r.name)} ${c.season}: Results & Rankings`, `${label}: Results`]),
          description: fitMeta(`Find ${series} ${c.season} downhill details for ${event}. Explore results and rankings.`),
        }];
      })),
    },
  };
  // Pages de la prod (build.py) exportées par pipeline/scripts/export_competition_pages.py : même rendu que la prod.
  const prod = prodPages(c.id);
  if (prod) {
    const seo = (x: ProdPage) => ({ title: x.title.replace(/\s*\|\s*RidersFanatics\s*$/, ""), description: x.description, absolute: !/\|\s*RidersFanatics\s*$/.test(x.title) });
    view.seo = {
      ...view.seo,
      overview: seo(prod.pages.season),
      riders: seo(prod.pages.riders),
      ...(prod.pages.standings ? { standings: seo(prod.pages.standings) } : {}),
      ...Object.fromEntries(Object.entries(prod.pages.rounds).map(([slug, x]) => [`round:${slug}`, seo(x)])),
    };
    // Titres de build.py : année en double, manches sans leur nom, « UCI Downhill » sur du ski (voir seo-title.ts).
    const uciDownhill = /\buci\b/i.test(c.name) && /downhill/i.test(c.discipline ?? "");
    const heading = (html: string) => html.match(/<h1\b[^>]*>([\s\S]*?)<\/h1>/)?.[1]?.replace(/<[^>]+>/g, "").trim() ?? "";
    for (const [key, value] of Object.entries(view.seo)) {
      const slug = key.startsWith("round:") ? key.slice(6) : null;
      const page = slug ? prod.pages.rounds[slug] : null;
      const event = slug ? (rounds.find((x) => x.slug === slug)?.name ?? (page ? heading(page.html) : "")) : "";
      view.seo[key] = {
        ...value,
        title: slug ? roundTitle(value.title, { series: c.name, season: c.season, event }, uciDownhill) : fixRepeatedYear(value.title),
        description: fixRepeatedYear(value.description),
      };
    }
    const fixPage = (x: ProdPage): ProdPage => ({ ...x, html: fixHeading(x.html) });
    view.pages = {
      ...prod.pages,
      season: fixPage(prod.pages.season), riders: fixPage(prod.pages.riders),
      ...(prod.pages.standings ? { standings: fixPage(prod.pages.standings) } : {}),
      rounds: Object.fromEntries(Object.entries(prod.pages.rounds).map(([slug, x]) => [slug, fixPage(x)])),
    };
    seoTitles.push(...Object.entries(view.seo).map(([key, x]) => ({ page: `${c.id} ${key}`, title: x.title })));
    if (prod.ics) {
      const dir = path.join(out, "..", "competitions", c.id);
      fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(path.join(dir, "season.ics"), prod.ics);
    }
  }
  write(path.join(compsDir, `${c.id}.json`), view);
}
{
  const seen = new Map<string, string[]>();
  for (const { page, title } of seoTitles) seen.set(title, [...(seen.get(title) ?? []), page]);
  const dup = [...seen.entries()].filter(([, pages]) => pages.length > 1);
  if (dup.length) console.log(`::warning::Titres de compétition en double : ${dup.map(([t, p]) => `« ${t} » (${p.join(", ")})`).join(" | ")}`);
}
const compIndex: CompetitionIndex = {
  generatedAt: new Date().toISOString(),
  competitions: competitions.map((c) => {
    const sv = standingsView(c);
    // Statut, compteurs et ordre de la carte calculés par build.py (export_competition_pages.py).
    const card = prodPages(c.id)?.card;
    return { id: c.id, name: c.name, shortName: c.shortName, sport: c.sport, discipline: c.discipline, season: c.season, logo: c.logo, rounds: getRounds(c).length, riders: sv.men.length + sv.women.length, teams: sv.teams.length, ...(card && { card }) };
  }),
  ...(yearShare() && { yearShare: yearShare()! }),
};
write(path.join(compsDir, "index.json"), compIndex);

// Sitemaps (servis par sitemap.php) : une section par type de page, avec la date de dernière modification
// réelle (dernière édition Notion derrière la page, pipeline : updated-at.json) et les images principales.
const updatedAt: { riders?: Record<string, string>; competitions?: Record<string, string> } = (() => {
  try { return JSON.parse(fs.readFileSync(path.join(process.cwd(), "data/notion/updated-at.json"), "utf8")); } catch { return {}; }
})();
const day = (iso: string | undefined) => (iso && /^\d{4}-\d{2}-\d{2}/.test(iso) ? iso.replace(/\.\d+(?=Z|[+-]\d{2}:?\d{2}$)/, "") : undefined);
const latest = (dates: (string | undefined)[]) => dates.filter((d): d is string => !!d).sort().at(-1);
const strip = (src: string | undefined | null) => (src ? src.replace(/^https?:\/\/[^/]+/, "") : undefined);
const allRiders = [...riders, ...winterRiders];
const riderDate = (slug: string) => day(updatedAt.riders?.[slug]);
const compDate = (id: string) => day(updatedAt.competitions?.[id]);
const ridersLatest = latest(allRiders.map((r) => riderDate(r.slug)));
const compsLatest = latest(getCompetitions().map((c) => compDate(c.id)));
const siteLatest = latest([ridersLatest, compsLatest]);
const entry = (p: string, lastmod?: string, images: (string | undefined | null)[] = []): SitemapEntry => {
  const imgs = [...new Set(images.map(strip).filter((x): x is string => !!x))];
  return { path: p, ...(lastmod && { lastmod }), ...(imgs.length && { images: imgs }) };
};
const GUIDES = ["en", "fr", "de", "es", "it", "pt", "nl", "pl", "ja", "zh-cn"];
const sitemap: { site: string; generatedAt: string; sections: Record<SitemapSection, SitemapEntry[]> } = {
  site: SITE_URL,
  generatedAt: new Date().toISOString(),
  sections: {
    // Hubs datés par leurs données ; pages éditoriales sans date (le code ne dit pas quand leur texte a changé).
    pages: [
      entry("/", siteLatest), entry("/riders", ridersLatest), entry("/standings", siteLatest), entry("/competitions", compsLatest),
      entry("/equipment", ridersLatest), entry("/brands", ridersLatest), entry("/compare", ridersLatest),
      ...["/about", "/methodology", "/data-license", "/affiliate-disclosure", "/privacy", "/contact"].map((p) => entry(p)),
    ],
    riders: allRiders.map((r) => entry(`/riders/${r.slug}`, riderDate(r.slug), [
      imageSet(`/img/riders-action/${r.slug}.webp`, 900, 900, true)?.src, imageSet(`/img/riders/${r.slug}.webp`, 400, 400, true)?.src,
    ])),
    competitions: getCompetitions().flatMap((c) => {
      const d = compDate(c.id), prod = prodPages(c.id), base = `/competitions/${c.id}`;
      const paths = prod
        ? [base, `${base}/riders`, ...(prod.pages.standings ? [`${base}/standings`] : []), ...prod.pages.roundOrder.map((slug) => `${base}/rounds/${slug}`)]
        : [base, `${base}/standings`, ...getRounds(c).map((x) => `${base}/rounds/${x.slug}`)];
      return paths.map((p, i) => entry(p, d, i === 0 ? [c.logo?.src] : []));
    }),
    // Une catégorie change quand le matériel d'un de ses riders change.
    equipment: getCategories().map((cat) => entry(`/equipment/${cat.slug}`, latest(allRiders
      .filter((r) => r.equipment.some((e) => categorySlug(e.category) === cat.slug)).map((r) => riderDate(r.slug))))),
    guides: GUIDES.map((l) => entry(`/guides/${l}`)),
  },
};
write(path.join(out, "sitemap-paths.json"), sitemap);
console.log(`export-data: ${riders.length} riders, ${competitions.length} competitions -> ${out}`);
console.log(`export-data teams: ${diag.withTeam}/${diag.riders} riders VTT avec team (historique Notion: ${diag.withHistory}), ${diag.noEquipment} sans équipement dont ${diag.noEquipmentWithTeam} avec team, vélo de team affiché: ${diag.teamBike}`);
console.log(`export-data winter: ${winterRiders.length} riders ski/snowboard, ${diag.winterPages} fiches de la prod`);
if (diag.unmatched.size) console.log(`export-data teams sans vélo de team: ${[...diag.unmatched].sort().join(" | ")}`);
if (diag.noLogo.size) console.log(`export-data teams sans logo: ${[...diag.noLogo].sort().join(" | ")}`);
if (diag.riders && !diag.withTeam) console.log("::warning::Aucun rider n'a de team : la base Notion Team Rider Link n'est peut-être pas partagée avec l'intégration.");
