import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";

const share = createRequire(import.meta.url)("../public/js/ranking-share.js") as {
  calendarEvents: (items: { name?: string; date?: string; endDate?: string }[], title: string, url: string) => { start: string; end: string }[];
  upcomingEvents: <T extends { end: string }>(events: T[], today?: string) => T[];
  localDay: (now?: Date) => string;
};

describe("Add to calendar du partage", () => {
  const events = share.calendarEvents([
    { name: "Passée", date: "2026-11-28", endDate: "2026-11-30" },
    { name: "En cours", date: "2026-12-01", endDate: "2026-12-03" },
    { name: "À venir", date: "2027-05-02" },
  ], "Cup", "https://example.test");
  it("ne garde que les épreuves dont le dernier jour n'est pas passé", () => {
    expect(share.upcomingEvents(events, "2026-12-03").map((e) => e.start)).toEqual(["2026-12-01", "2027-05-02"]);
    expect(share.upcomingEvents(events, "2026-12-04").map((e) => e.start)).toEqual(["2027-05-02"]);
    expect(share.upcomingEvents(events, "2027-05-03")).toEqual([]);
  });
  it("aujourd'hui dans le fuseau du visiteur", () => {
    expect(share.localDay(new Date(2027, 0, 5, 23, 30))).toBe("2027-01-05");
  });
});
