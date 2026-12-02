import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { beforeAll, describe, expect, it } from "vitest";

const out = fs.mkdtempSync(path.join(os.tmpdir(), "rf-export-"));

describe("export des données (un JSON par rider, aucune page)", () => {
  beforeAll(() => {
    execFileSync("node", ["--conditions", "react-server", "--import", "tsx", "scripts/export-data.ts", out], { cwd: path.resolve(__dirname, ".."), stdio: "pipe" });
  }, 60000);

  const read = (f: string) => JSON.parse(fs.readFileSync(path.join(out, f), "utf8"));

  it("publie un JSON par rider et un index cohérent", () => {
    const index = read("riders/index.json");
    expect(index.riders.length).toBeGreaterThan(40);
    for (const row of index.riders) expect(fs.existsSync(path.join(out, `riders/${row.slug}.json`))).toBe(true);
  });
  it("chaque fiche porte ses métadonnées SEO et son JSON-LD", () => {
    const r = read("riders/loic-bruni.json");
    expect(r.seo.title).toContain("Loïc Bruni");
    expect(r.seo.ld["@type"]).toBe("ProfilePage");
    expect(r.flat.length).toBeGreaterThan(5);
    expect(r.banner.map((b: { slot: string }) => b.slot)).toEqual(["shock", "frame", "fork"]);
    expect(r.groups[0].items[0].categorySlug).toBeTruthy();
    expect(r.snapshot).toBeUndefined(); // sections « Tracked performance » et « Build context » retirées
    expect(r.summary).toBeUndefined();
    expect(r.banner[1].reveal?.draw).toMatch(/\/reveal\/frame-.*-draw\.svg$/); // animation du cadre
  });
  it("les slugs sont sûrs (utilisés dans l'URL et le chemin du fichier)", () => {
    for (const row of read("riders/index.json").riders) expect(row.slug).toMatch(/^[a-z0-9]+(?:-[a-z0-9]+)*$/);
  });
  it("le sitemap référence les riders", () => {
    const s = read("sitemap-paths.json");
    expect(s.riders).toContain("/riders/loic-bruni");
    expect(s.static).toContain("/standings");
  });
});
