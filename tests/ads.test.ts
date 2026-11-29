import { describe, expect, it } from "vitest";
import { hasAdConsent, isProductionHost, validAdIds, type TcData } from "@/lib/ads";

const granted: TcData = {
  cmpStatus: "loaded", tcString: "abc", eventStatus: "useractioncomplete",
  vendor: { consents: { 755: true } },
  purpose: { consents: { 1: true, 2: true, 3: true, 4: true, 7: true, 9: true, 10: true } },
};

describe("consentement publicitaire", () => {
  it("accepte seulement un consentement complet", () => {
    expect(hasAdConsent(granted, true)).toBe(true);
  });
  it("refuse sans CMP chargée, sans TC string ou en cas d'échec", () => {
    expect(hasAdConsent(null, true)).toBe(false);
    expect(hasAdConsent(granted, false)).toBe(false);
    expect(hasAdConsent({ ...granted, tcString: "" }, true)).toBe(false);
    expect(hasAdConsent({ ...granted, cmpStatus: "loading" }, true)).toBe(false);
    expect(hasAdConsent({ ...granted, eventStatus: "cmpuishown" }, true)).toBe(false);
  });
  it("refuse sans consentement Google (755) ou si une finalité manque", () => {
    expect(hasAdConsent({ ...granted, vendor: { consents: { 755: false } } }, true)).toBe(false);
    expect(hasAdConsent({ ...granted, purpose: { consents: { ...granted.purpose!.consents, 7: false } } }, true)).toBe(false);
  });
  it("respecte les restrictions éditeur", () => {
    expect(hasAdConsent({ ...granted, publisher: { restrictions: { 2: { 755: 0 } } } }, true)).toBe(false);
    expect(hasAdConsent({ ...granted, publisher: { restrictions: { 2: { 755: 1 } } } }, true)).toBe(true);
  });
  it("hôtes et identifiants", () => {
    expect(isProductionHost("ridersfanatics.com")).toBe(true);
    expect(isProductionHost("preprod.ridersfanatics.com")).toBe(false);
    expect(validAdIds("ca-pub-6372404738608947", "7556439197")).toBe(true);
    expect(validAdIds("ca-pub-123", "7556439197")).toBe(false);
  });
});
