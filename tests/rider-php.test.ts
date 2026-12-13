import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";

const hasPhp = spawnSync("php", ["-v"]).status === 0;
// RF_SITE_URL (posé en CI) remplace l'hôte de la requête : on le retire pour tester l'hôte simulé.
const { RF_SITE_URL: _ignored, ...phpEnv } = process.env; // eslint-disable-line @typescript-eslint/no-unused-vars

/** Coquille minimale imitant la sortie Next : jetons dans <title>/<meta> ET dans le flux self.__next_f.
 *  Comme Next (metadataBase), l'URL de l'image est préfixée par l'hôte : rider.php ne doit pas le doubler. */
function shell() {
  const row = '1f:[["$","title","0",{"children":"__RF_TITLE__"}],["$","meta","1",{"name":"description","content":"__RF_DESCRIPTION__"}]]\n';
  const flight = JSON.stringify([1, row]);
  return `<!doctype html><html><head><title>__RF_TITLE__</title><meta name="description" content="__RF_DESCRIPTION__"><link rel="canonical" href="https://x.test/riders/__RF_SLUG__"><meta property="og:image" content="https://x.test/__RF_IMAGE__"></head><body><script>self.__next_f.push(${flight})</script></body></html>`;
}

function render(slug: string, rider: Record<string, unknown>) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-php-"));
  fs.mkdirSync(path.join(dir, "riders"), { recursive: true });
  fs.mkdirSync(path.join(dir, "data/riders"), { recursive: true });
  for (const f of ["rider.php", "_rf.php", "_guard.php"]) fs.copyFileSync(path.resolve(__dirname, "../public", f), path.join(dir, f));
  fs.writeFileSync(path.join(dir, "riders/template.html"), shell());
  fs.writeFileSync(path.join(dir, "data/riders", `${slug}.json`), JSON.stringify(rider));
  const code = `$_GET['slug']=${JSON.stringify(slug)}; $_SERVER['HTTP_HOST']='x.test'; $_SERVER['HTTPS']='on'; require ${JSON.stringify(path.join(dir, "rider.php"))};`;
  return execFileSync("php", ["-r", code], { cwd: dir, env: phpEnv }).toString();
}

const rider = (name: string, desc = "d") => ({
  slug: "a", name, seo: { title: `${name} — setup`, description: desc, image: "/img/a.jpg", ld: { "@type": "Person", name } },
});

/** Lit le flux comme le fait Next : chaîne JS -> ligne -> JSON. */
function flightRow(html: string) {
  const m = html.match(/<script>self\.__next_f\.push\(([\s\S]*?)\)<\/script>/)!;
  const text: string = eval(m[1])[1];
  return JSON.parse(text.split("\n")[0].slice(3));
}

describe.skipIf(!hasPhp)("rider.php", () => {
  it("remplace les jetons et reste lisible pour Next, même avec des caractères hostiles", () => {
    for (const name of ["Oisin O'Callaghan", 'Say "hi"', "Back\\slash", "Tom & <Jerry> </script>", "Émile 🚵"]) {
      const html = render("a", rider(name, `Desc "${name}"`));
      expect(html).not.toContain("__RF_");
      const row = flightRow(html);
      expect(row[0][3].children).toBe(`${name} — setup | RidersFanatics`);
      expect(row[1][3].content).toBe(`Desc "${name}"`);
      // l'HTML ne doit jamais contenir un </script> issu des données
      expect(html.match(/<\/script>/g)!.length).toBe(3);
    }
  });
  it("échappe en HTML le titre, la description et l'image hors du flux", () => {
    const html = render("a", rider('A & "B"'));
    expect(html).toContain("<title>A &amp; &quot;B&quot; — setup | RidersFanatics</title>");
    expect(html).toContain('og:image" content="https://x.test/img/a.jpg"');
  });
  it("annonce la photo principale dès le <head> (chemins locaux seulement)", () => {
    const hero = { src: "/img/riders-action/a.jpg?v=1", srcSet: "/img/riders-action/a-480.webp?v=2 480w, /img/riders-action/a.webp?v=3 900w", width: 900, height: 900 };
    const html = render("a", { ...rider("A"), hero });
    expect(html).toMatch(/^<!doctype html><html><head><link rel="preload" as="image" fetchpriority="high" href="\/img\/riders-action\/a.jpg\?v=1" imagesrcset="\/img\/riders-action\/a-480.webp\?v=2 480w, \/img\/riders-action\/a.webp\?v=3 900w" imagesizes="\(max-width: 800px\) 100vw, 50vw">/);
    expect(render("a", { ...rider("A"), hero: { ...hero, src: "//evil.test/x.jpg" } })).not.toContain('rel="preload"');
    expect(render("a", rider("A"))).not.toContain('rel="preload"');
  });
  it("injecte le JSON-LD et les données du rider", () => {
    const html = render("a", rider("Ana"));
    expect(html).toMatch(/<script type="application\/ld\+json">\{"@type":"Person","name":"Ana"\}<\/script>/);
    expect(html).toContain('<script id="rf-data" type="application/json">');
  });
  it("répond 404 pour un slug inconnu ou invalide", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-php-"));
    for (const f of ["rider.php", "_rf.php", "_guard.php"]) fs.copyFileSync(path.resolve(__dirname, "../public", f), path.join(dir, f));
    for (const slug of ["missing", "../etc/passwd", "UPPER", "template"]) {
      const code = `$_GET['slug']=${JSON.stringify(slug)}; require 'rider.php'; echo http_response_code();`;
      // php-cli ne positionne pas le code de réponse : on vérifie surtout l'absence de fuite de contenu
      const out = execFileSync("php", ["-r", code], { cwd: dir, env: phpEnv }).toString();
      expect(out).toContain("Not found");
    }
  });
  it("renvoie en 301 une ancienne adresse dont Notion a changé l'ordre du nom", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-php-"));
    fs.mkdirSync(path.join(dir, "data/riders"), { recursive: true });
    for (const f of ["rider.php", "_rf.php", "_guard.php"]) fs.copyFileSync(path.resolve(__dirname, "../public", f), path.join(dir, f));
    fs.writeFileSync(path.join(dir, "data/riders/castellanos-liberal-daniel.json"), JSON.stringify(rider("D")));
    const status = (slug: string) => execFileSync("php", ["-r", `$_GET['slug']=${JSON.stringify(slug)}; $_SERVER['HTTP_HOST']='x.test'; register_shutdown_function(function () { echo '|', http_response_code(); }); require 'rider.php';`], { cwd: dir, env: phpEnv }).toString();
    expect(status("daniel-castellanos-liberal")).toBe("|301");
    expect(status("liberal-daniel-castellanos")).toBe("|301");
    expect(status("someone-else")).toMatch(/Not found[\s\S]*\|404$/);
  });
});

describe.skipIf(!hasPhp)("competition.php", () => {
  function run(query: Record<string, string | undefined>, comp: Record<string, unknown>) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-php-"));
    for (const d of ["competitions", "data/competitions"]) fs.mkdirSync(path.join(dir, d), { recursive: true });
    for (const f of ["competition.php", "_rf.php"]) fs.copyFileSync(path.resolve(__dirname, "../public", f), path.join(dir, f));
    fs.writeFileSync(path.join(dir, "competitions/template.html"), shell().replace("riders/__RF_SLUG__", "__RF_PATH__"));
    fs.writeFileSync(path.join(dir, "data/competitions/c1.json"), JSON.stringify(comp));
    const code = `$_GET=json_decode(${JSON.stringify(JSON.stringify(query))}, true); $_SERVER['HTTP_HOST']='x.test'; $_SERVER['HTTPS']='on'; require 'competition.php';`;
    return execFileSync("php", ["-r", code], { cwd: dir, env: phpEnv }).toString();
  }
  const comp = {
    id: "c1", name: "Cup & Co",
    seo: { overview: { title: "Cup & Co", description: "o" }, standings: { title: "Cup standings", description: "s" }, "round:r1": { title: "Round \"1\"", description: "r" } },
  };

  it("choisit les métadonnées selon la vue et construit le canonical", () => {
    expect(run({ id: "c1" }, comp)).toContain("<title>Cup &amp; Co | RidersFanatics</title>");
    expect(run({ id: "c1" }, comp)).toContain('href="https://x.test/competitions/c1"');
    expect(run({ id: "c1", view: "standings" }, comp)).toContain('href="https://x.test/competitions/c1/standings"');
    const html = run({ id: "c1", view: "rounds", round: "r1" }, comp);
    expect(html).toContain('href="https://x.test/competitions/c1/rounds/r1"');
    expect(flightRow(html)[0][3].children).toBe('Round "1" | RidersFanatics');
  });
  it("pose la classe de page d'origine sur <body> selon la vue", () => {
    expect(run({ id: "c1" }, comp)).toContain('<body class="competition-detail-page">');
    expect(run({ id: "c1", view: "standings" }, comp)).toContain('<body class="competition-standings-page">');
    expect(run({ id: "c1", view: "rounds", round: "r1" }, comp)).toContain('<body class="competition-round-page">');
  });
  it("404 pour une vue ou une manche inconnue ou mal formée", () => {
    for (const q of [{ id: "c1", view: "rounds", round: "nope" }, { id: "c1", view: "standings", round: "r1" }, { id: "../x" }, { id: "c1", view: "evil" }]) {
      expect(run(q, comp)).toContain("Not found");
    }
  });
});
