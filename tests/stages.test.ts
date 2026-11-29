import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { countsAsStart, historyPlace, resultStage, resultStatus, stageSummary, timeValue } from "@/lib/domain/results";

describe("règles de résultats (qualification et finale)", () => {
  it("DNS n'est pas un départ ; DNF et DSQ le sont ; `participated` fait foi", () => {
    expect(countsAsStart({ result: "DNS" })).toBe(false);
    expect(countsAsStart({ result: "DNF" })).toBe(true);
    expect(countsAsStart({ result: "DSQ" })).toBe(true);
    expect(countsAsStart({ result: "DNS", participated: true })).toBe(true);
    expect(resultStatus({ result: "Q1 DNF" })).toBe("DNF");
  });
  it("les anciens exports sans phases sont lus comme une finale", () => {
    const h = { year: 2026, event: "X", category: "C", result: "9th", place: 9, points: 80 };
    expect(resultStage(h, "Final")).toBe(h);
    expect(resultStage(h, "Qualifier")).toBeNull();
    expect(stageSummary(h, "Qualifier")).toEqual({ label: "—", points: null });
    expect(stageSummary(h, "Final")).toEqual({ label: "9th", points: 80 });
  });
  it("la position vient de la place saisie, sinon du barème propre au genre", () => {
    expect(historyPlace({ place: 3, points: null, result: "3rd" })).toBe(3);
    expect(historyPlace({ place: null, points: 90, result: null }, "men")).toBe(7);
    expect(historyPlace({ place: null, points: 80, result: null }, "women")).toBe(7);
    expect(historyPlace({ place: null, points: null, result: "DNF" })).toBeNull();
  });
  it("un statut n'est jamais pris pour un temps", () => {
    expect(timeValue({ time: "3:01.250" })).toBe("3:01.250");
    expect(timeValue({ time: "DNF" })).toBe("");
    expect(timeValue({ time: null })).toBe("");
  });
});

describe("export avec des données au format Notion (phases Qualifier / Final)", () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "rf-stages-"));
  const read = (f: string) => JSON.parse(fs.readFileSync(path.join(out, f), "utf8"));
  beforeAll(() => {
    execFileSync("node", ["--conditions", "react-server", "--import", "tsx", "scripts/export-data.ts", out], {
      cwd: path.resolve(__dirname, ".."), stdio: "pipe",
      env: { ...process.env, RF_DATA_PATH: path.resolve(__dirname, "fixtures/notion-stages-riders.json"), RF_COMPETITIONS_PATH: path.resolve(__dirname, "fixtures/notion-stages-competitions.json") },
    });
  }, 60000);

  const comp = () => read("competitions/uci-mtb-world-cup-dh-2026.json");

  it("trouve les deux manches et les deux phases", () => {
    const c = comp();
    expect(c.rounds.map((r: { slug: string }) => r.slug)).toEqual(["leogang", "lenzerheide"]);
    expect(c.results.leogang.stages).toEqual(["Qualifier", "Final"]);
  });
  it("classe chaque phase : classés d'abord, puis DNF, DSQ, DNS", () => {
    const f = comp().results.leogang.byStage.Final.women.map((r: { name: string; result: string }) => `${r.name}:${r.result}`);
    expect(f).toEqual(["Ana Alpha:1st", "Bea Beta:DNF"]); // Fay (qualif DNS seulement) n'a pas de finale
    const q = comp().results.leogang.byStage.Qualifier.women.map((r: { name: string }) => r.name);
    expect(q).toEqual(["Ana Alpha", "Bea Beta", "Fay Foxtrot"]); // 1ʳᵉ, 2ᵉ, puis DNS en dernier
  });
  it("affiche les temps et les points seulement quand ils existent, sans prendre un statut pour un temps", () => {
    const fin = comp().results.leogang.byStage.Final.women;
    expect(fin[0].time).toBe("3:01.250");
    expect(fin[1].time).toBeNull(); // DNF
    expect(fin[1].points).toBeNull();
    expect(comp().results.leogang.byStage.Qualifier.men.every((r: { points: number | null }) => r.points === null)).toBe(true);
  });
  it("les points de saison additionnent qualification et finale (Ana : 200 + 160)", () => {
    const ana = comp().standings.women.find((r: { name: string }) => r.name === "Ana Alpha");
    expect(ana.total).toBe(360);
    expect(comp().standings.women[0].name).toBe("Ana Alpha");
    expect(comp().standings.men[0].name).toBe("Dan Delta"); // 140 + 200 > 200
  });
  it("les vainqueurs viennent de la place finale de la manche", () => {
    const [leogang, lenz] = comp().rounds;
    expect(leogang.winners.men.name).toBe("Carl Charlie");
    expect(lenz.winners.men.name).toBe("Dan Delta");
    expect(lenz.winners.women.name).toBe("Bea Beta");
  });
  it("le classement par équipe d'une phase ignore DNS et pilotes sans équipe", () => {
    const teams = comp().results.leogang.byStage.Final.teams;
    expect(teams.map((t: { team: string }) => t.team)).toEqual(["Team Two", "Team One"]);
    expect(teams[0]).toMatchObject({ points: 340, count: 2 }); // 200 + 140, sans Eli (sans équipe)
  });
  it("la fiche rider montre Qualifier et Final et un lien vers la manche", () => {
    const r = read("riders/ana-alpha.json");
    expect(r.results.rows[0]).toMatchObject({ href: "/competitions/uci-mtb-world-cup-dh-2026/rounds/leogang", q: { label: "1st", points: null }, f: { label: "1st", points: 200 }, cls: "podium p1" });
    const carl = read("riders/carl-charlie.json").results.rows[1]; // Lenzerheide : qualification DNS, pas de finale
    expect(carl.q.label).toBe("DNS");
    expect(carl.f.label).toBe("—");
  });
  it("un rider qui n'a que des DNS garde sa fiche mais sans résultat classé", () => {
    const fay = read("riders/fay-foxtrot.json");
    expect(fay.results.rows[0].q.label).toBe("DNS");
    expect(fay.results.rows[0].f.label).toBe("—");
    expect(fay.points).toBe(0);
  });
});
