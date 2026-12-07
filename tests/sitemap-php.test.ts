import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";

const hasPhp = spawnSync("php", ["-v"]).status === 0;

const data = {
  site: "https://x.test",
  sections: {
    pages: [{ path: "/", lastmod: "2026-12-01T10:00:00Z" }, { path: "/privacy" }],
    riders: [
      { path: "/riders/a", lastmod: "2026-11-02T08:00:00Z", images: ["/img/riders/a.webp?v=1", "//evil.test/x.jpg"] },
      { path: "/riders/b", lastmod: "not a date" },
      { path: "/riders/<script>" },
    ],
    competitions: [{ path: "/competitions/c", lastmod: "2026-12-03T00:00:00Z", images: ["/img/competitions/c.png"] }],
    equipment: [],
    guides: [{ path: "/guides/en" }, { path: "/guides/zh-cn" }],
  },
};

function get(part?: string) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rf-sitemap-"));
  fs.mkdirSync(path.join(dir, "data"));
  fs.copyFileSync(path.resolve(__dirname, "../public/sitemap.php"), path.join(dir, "sitemap.php"));
  fs.writeFileSync(path.join(dir, "data/sitemap-paths.json"), JSON.stringify(data));
  const code = `${part ? `$_GET['part']=${JSON.stringify(part)};` : ""} require ${JSON.stringify(path.join(dir, "sitemap.php"))};`;
  return execFileSync("php", ["-r", code], { cwd: dir }).toString();
}

describe.skipIf(!hasPhp)("sitemap.php", () => {
  it("l'index liste un sitemap par section non vide, daté par sa page la plus récente", () => {
    const xml = get();
    expect(xml).toContain("<sitemapindex");
    expect(xml).toContain("<sitemap><loc>https://x.test/sitemap-pages.xml</loc><lastmod>2026-12-01T10:00:00Z</lastmod></sitemap>");
    expect(xml).toContain("<sitemap><loc>https://x.test/sitemap-riders.xml</loc><lastmod>2026-11-02T08:00:00Z</lastmod></sitemap>");
    expect(xml).toContain("<sitemap><loc>https://x.test/sitemap-guides.xml</loc></sitemap>");
    expect(xml).not.toContain("sitemap-equipment.xml");
  });
  it("chaque URL porte sa vraie date et ses images locales ; rien d'invalide ne sort", () => {
    const xml = get("riders");
    expect(xml).toContain('xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"');
    expect(xml).toContain("<url><loc>https://x.test/riders/a</loc><lastmod>2026-11-02T08:00:00Z</lastmod><image:image><image:loc>https://x.test/img/riders/a.webp?v=1</image:loc></image:image></url>");
    expect(xml).toContain("<url><loc>https://x.test/riders/b</loc></url>");
    expect(xml).not.toContain("evil.test");
    expect(xml).not.toContain("script");
  });
  it("les guides s'annoncent mutuellement (hreflang) avec l'anglais par défaut", () => {
    const xml = get("guides");
    expect(xml).toContain('hreflang="zh-CN" href="https://x.test/guides/zh-cn"');
    expect(xml).toContain('hreflang="x-default" href="https://x.test/guides/en"');
  });
});
