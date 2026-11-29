import path from "node:path";
import { beforeAll, describe, expect, it } from "vitest";

describe("chargeur de riders (snapshot Notion)", () => {
  let riders: Awaited<ReturnType<typeof import("@/lib/data/riders")["getRiders"]>>;
  beforeAll(async () => {
    process.env.RF_DATA_PATH = path.resolve(__dirname, "fixtures/notion-riders.json");
    riders = (await import("@/lib/data/riders")).getRiders();
  });

  it("utilise rider-routes via le handle Instagram sans @", () => {
    expect(riders[0].slug).toBe("max-alran");
  });
  it("normalise les noms en MAJUSCULES", () => {
    expect(riders[0].display_name).toBe("Max Alran");
    expect(riders[1].display_name).toBe("Marine Cabirou");
  });
  it("génère des slugs uniques en cas d'homonymes", () => {
    const slugs = riders.map((r) => r.slug);
    expect(new Set(slugs).size).toBe(slugs.length);
  });
  it("complète les champs absents", () => {
    expect(riders[2].equipment).toEqual([]);
    expect(riders[2].competition_history).toEqual([]);
  });
});
