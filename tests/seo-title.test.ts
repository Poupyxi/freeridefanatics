import { describe, expect, it } from "vitest";
import { fixHeading, fixRepeatedYear, roundTitle, withoutYear } from "../lib/domain/seo-title";

describe("titres des pages de compétition (build.py)", () => {
  it("une seule année, celle du nom Notion", () => {
    expect(fixRepeatedYear("UCI World Series - 2026 2026: Results & Rankings")).toBe("UCI World Series 2026: Results & Rankings");
    expect(fixRepeatedYear("La Thuile - 2027 2026 | Upcoming UCI Downhill Event")).toBe("La Thuile 2027 | Upcoming UCI Downhill Event");
    expect(fixRepeatedYear("YETI Snowbird Pro by Stifel -2027 2026 | Upcoming UCI Downhill Event")).toBe("YETI Snowbird Pro by Stifel 2027 | Upcoming UCI Downhill Event");
    expect(fixRepeatedYear("Crankworkx 2027 2027: Calendar & Event Dates")).toBe("Crankworkx 2027: Calendar & Event Dates");
    expect(fixRepeatedYear("Red Bull Hardline 2026: Results")).toBe("Red Bull Hardline 2026: Results");
  });
  it("le nom de la manche est toujours dans le titre", () => {
    const ctx = { series: "UCI World Series - 2026", season: 2026, event: "Leogang - 2026" };
    expect(roundTitle("UCI World Series - 2026 2026: Results & Rankings", ctx, true)).toBe("UCI World Series – Leogang 2026: Results & Rankings");
    const cerro = { series: "RedBull CerroAbajo - 2026", season: 2026, event: "Valparaíso" };
    expect(roundTitle("RedBull CerroAbajo - 2026 2026: Results & Rankings", cerro, false)).toBe("RedBull CerroAbajo – Valparaíso 2026: Results & Rankings");
  });
  it("« Upcoming UCI Downhill Event » seulement pour la descente UCI, et une manche partagée garde deux titres distincts", () => {
    const fwt = { series: "FreeRideWorldTour - 2027", season: 2027, event: "Georgia Pro -" };
    expect(roundTitle("Georgia Pro - 2027 2026 | Upcoming UCI Downhill Event", fwt, false)).toBe("Georgia Pro 2027 | Upcoming FreeRideWorldTour Event");
    const dh = roundTitle("La Thuile - 2027 2026 | Upcoming UCI Downhill Event", { series: "UCI WORLD Series DH 2027", season: 2027, event: "La Thuile -" }, true);
    const cc = roundTitle("La Thuile - 2027 2026 | Upcoming UCI Downhill Event", { series: "UCI WORLD Series CC 2027", season: 2027, event: "La Thuile -" }, false);
    expect(dh).toBe("La Thuile 2027 | Upcoming UCI Downhill Event");
    expect(cc).toBe("La Thuile 2027 | Upcoming UCI WORLD Series CC Event");
  });
  it("titre visible sans tiret orphelin", () => {
    expect(fixHeading('<div><h1 class="x">Leogang -</h1></div>')).toBe('<div><h1 class="x">Leogang</h1></div>');
    expect(fixHeading("<h1>Pal - Arinsal</h1>")).toBe("<h1>Pal - Arinsal</h1>");
    expect(withoutYear("Mona Yongpyong - 2026")).toBe("Mona Yongpyong");
  });
});
