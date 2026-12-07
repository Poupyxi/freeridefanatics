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
  it("le sitemap est découpé par type de page, avec des dates et des images valides", () => {
    const s = read("sitemap-paths.json");
    expect(Object.keys(s.sections)).toEqual(["pages", "riders", "competitions", "equipment", "guides"]);
    const paths = (k: string) => s.sections[k].map((e: { path: string }) => e.path);
    expect(paths("riders")).toContain("/riders/loic-bruni");
    expect(paths("pages")).toContain("/standings");
    expect(paths("competitions").length).toBeGreaterThan(1);
    expect(paths("guides")).toContain("/guides/zh-cn");
    const all = Object.values(s.sections).flat() as { path: string; lastmod?: string; images?: string[] }[];
    expect(new Set(all.map((e) => e.path)).size).toBe(all.length);
    for (const e of all) {
      expect(e.path).toMatch(/^\/[a-z0-9/-]*$/);
      if (e.lastmod) expect(e.lastmod).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})$/);
      for (const src of e.images ?? []) expect(src).toMatch(/^\/img\//);
    }
  });
});
