import { describe, expect, it } from "vitest";
import { isCalendarOver, localToday } from "@/lib/calendar-cta";

describe("bouton « Add to calendar »", () => {
  it("masqué quand la dernière date est antérieure à aujourd'hui", () => {
    expect(isCalendarOver("2026-12-01", "2026-12-02")).toBe(true);
  });
  it("visible le dernier jour et avant", () => {
    expect(isCalendarOver("2026-12-02", "2026-12-02")).toBe(false);
    expect(isCalendarOver("2027-03-15", "2026-12-02")).toBe(false);
  });
  it("visible quand la date manque ou est illisible", () => {
    expect(isCalendarOver(null, "2026-12-02")).toBe(false);
    expect(isCalendarOver("", "2026-12-02")).toBe(false);
    expect(isCalendarOver("bientôt", "2026-12-02")).toBe(false);
  });
  it("aujourd'hui dans le fuseau du visiteur", () => {
    expect(localToday(new Date(2026, 0, 5, 23, 30))).toBe("2026-01-05");
  });
});
