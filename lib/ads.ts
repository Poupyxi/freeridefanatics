/**
 * Politique de consentement publicitaire (port de footer-ad.js).
 * Consentement explicite exigé partout, y compris hors EEE : fournisseur Google (755)
 * et finalités TCF 1, 2, 3, 4, 7, 9, 10, en respectant les restrictions éditeur.
 */
export const GOOGLE_VENDOR_ID = 755;
export const REQUIRED_PURPOSES = [1, 2, 3, 4, 7, 9, 10] as const;

export interface TcData {
  cmpStatus?: string;
  tcString?: string;
  eventStatus?: string;
  vendor?: { consents?: Record<number, boolean> };
  purpose?: { consents?: Record<number, boolean> };
  publisher?: { restrictions?: Record<number, Record<number, number | undefined> | undefined> };
}

export function hasAdConsent(data: TcData | null | undefined, success: boolean): boolean {
  if (!success || !data || data.cmpStatus !== "loaded" || !data.tcString) return false;
  if (!["tcloaded", "useractioncomplete"].includes(data.eventStatus ?? "")) return false;
  if (data.vendor?.consents?.[GOOGLE_VENDOR_ID] !== true) return false;
  return REQUIRED_PURPOSES.every((p) => {
    const restriction = data.publisher?.restrictions?.[p];
    return (
      data.purpose?.consents?.[p] === true &&
      (!restriction || restriction[GOOGLE_VENDOR_ID] === undefined || restriction[GOOGLE_VENDOR_ID] === 1)
    );
  });
}

export const isProductionHost = (hostname: string) => /^(www\.)?ridersfanatics\.com$/.test(hostname);
export const validAdIds = (client: string | null | undefined, slot: string | null | undefined) =>
  /^ca-pub-\d{16}$/.test(client ?? "") && /^\d{10}$/.test(slot ?? "");
