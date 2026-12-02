import { describe, expect, it } from "vitest";
import { getCompetitions, getRounds, getStandings, getTeamStandings } from "@/lib/domain/competitions";
import { equipmentFamily, getCategories } from "@/lib/domain/equipment";
import { POINTS_LADDERS, isParticipation, pointsForPlace } from "@/lib/domain/ladders";

const comp = () => getCompetitions()[0];

describe("barèmes", () => {
  it("hommes et femmes divergent après la 6e place", () => {
    expect(pointsForPlace("men", 7)).toBe(90);
    expect(pointsForPlace("women", 7)).toBe(80);
    expect(POINTS_LADDERS.men.slice(0, 6)).toEqual(POINTS_LADDERS.women.slice(0, 6));
  });
  it("DNS n'est pas une participation, DNF et DSQ le sont", () => {
    expect(isParticipation("DNS")).toBe(false);
    expect(isParticipation("DNF")).toBe(true);
    expect(isParticipation("DSQ")).toBe(true);
  });
});

describe("classements (parité avec le site d'origine)", () => {
  it("6 manches dans l'ordre du calendrier", () => {
    expect(getRounds(comp()).map((r) => r.slug)).toEqual([
      "mona-yongpyong", "loudenvielle", "leogang", "lenzerheide", "la-thuile", "pal-arinsal",
    ]);
  });
  it("hommes : Williams et Iles à 708, départagés par le countback", () => {
    const men = getStandings(comp(), "men");
    expect(men[0].rider.display_name).toBe("Jordan Williams");
    expect(men[0].total).toBe(708);
    expect(men[1].total).toBe(708);
    expect(men[2].rider.display_name).toBe("Asa Vermette");
  });
  it("femmes : Höll en tête avec 1055", () => {
    const w = getStandings(comp(), "women");
    expect(w[0].rider.display_name).toBe("Valentina Höll");
    expect(w[0].total).toBe(1055);
  });
  it("équipes", () => {
    const t = getTeamStandings(comp());
    expect(t.slice(0, 3).map((x) => x.total)).toEqual([2323, 2011, 1659]);
  });
});

describe("équipement", () => {
  it("regroupe les alias et classe par nombre de riders", () => {
    const frames = getCategories().find((c) => c.category === "Frame")!;
    expect(frames.products[0].brand).toBe("Commençal");
    // Famille : V5 et V5.2 sont le même cadre.
    expect(frames.products[0].model).toBe("Supreme DH V5");
    expect(frames.slug).toBe("frame");
  });
  it("regroupe les variantes perso d'un même produit (famille)", () => {
    expect(equipmentFamily("Commençal", "COMMENCAL_SUPREME DH V5.2 PURE WHITE 2027 AmauryPierron", "Amaury Pierron")).toBe("Supreme DH V5");
    expect(equipmentFamily("Commençal", "Supreme DH V5.2_Mullet")).toBe("Supreme DH V5");
    expect(equipmentFamily("Santa Cruz", "V10_Jackson Goldstone", "Jackson Goldstone")).toBe("V10");
    expect(equipmentFamily("Pivot", "Phoenix_2026")).toBe("Phoenix");
    expect(equipmentFamily("Renthal", "Fatbar Carbon 20mm Rise_M172")).toBe("Fatbar Carbon");
    expect(equipmentFamily("Commençal", "Meta V5")).toBe("Meta V5");
  });
  it("catégories sans modèle exclues des classements", () => {
    for (const c of getCategories()) for (const p of c.products) expect(p.model).not.toBe("");
  });
});

import { hasDiscipline } from "@/lib/domain/disciplines";
describe("disciplines (port de rider_has_discipline)", () => {
  it("un rider Notion sans discipline n'est publié nulle part", () => {
    expect(hasDiscipline({ discipline: "", disciplines: [] }, "bike")).toBe(false);
    expect(hasDiscipline({ discipline: "", disciplines: [] }, "ski")).toBe(false);
  });
  it("discipline explicite exacte pour le VTT, mots entiers pour l'hiver, multisport accepté", () => {
    expect(hasDiscipline({ discipline: "", disciplines: ["Bike Downhill"] }, "bike")).toBe(true);
    expect(hasDiscipline({ discipline: "", disciplines: ["Ski Freeride"] }, "bike")).toBe(false);
    expect(hasDiscipline({ discipline: "", disciplines: ["Ski Freeride", "Bike Downhill"] }, "ski")).toBe(true);
    expect(hasDiscipline({ discipline: "", disciplines: ["Snowboard Freeride"] }, "ski")).toBe(false);
  });
  it("l'ancien fichier sans `disciplines` retombe sur le champ discipline", () => {
    expect(hasDiscipline({ discipline: "UCI MTB World Cup Downhill (DH)" }, "bike")).toBe(true);
  });
});
