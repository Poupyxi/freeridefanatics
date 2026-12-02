"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { GTM_ID } from "@/lib/site";
import { isProductionHost } from "@/lib/ads";
import styles from "./AnalyticsConsent.module.css";

const KEY = "rf_analytics_consent";
let loaded = false;

function loadAnalytics() {
  if (loaded) return;
  loaded = true;
  const w = window as unknown as { dataLayer?: unknown[] };
  w.dataLayer = w.dataLayer || [];
  w.dataLayer.push({ "gtm.start": Date.now(), event: "gtm.js" });
  const s = document.createElement("script");
  s.async = true;
  s.src = `https://www.googletagmanager.com/gtm.js?id=${GTM_ID}`;
  document.head.appendChild(s);
}
const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const write = (v: string) => { try { localStorage.setItem(KEY, v); } catch { /* ignoré */ } };

/** GTM n'est chargé qu'en production et après acceptation explicite. */
export default function AnalyticsConsent() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!isProductionHost(location.hostname)) return;
    const choice = read();
    if (choice === "granted") loadAnalytics();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- lecture du choix stocké côté client uniquement
    else if (choice !== "denied") setOpen(true);
    const show = () => setOpen(true);
    window.addEventListener("rf:show-consent", show);
    return () => window.removeEventListener("rf:show-consent", show);
  }, []);

  if (!open) return null;
  const choose = (v: "granted" | "denied") => { write(v); setOpen(false); if (v === "granted") loadAnalytics(); };
  return (
    <section className={styles.banner} role="dialog" aria-label="Analytics preferences">
      <div>
        <strong>Anonymous audience measurement</strong>
        <p>Allow Google Analytics to help us understand which rider and competition pages are useful. Analytics stays disabled until you accept. <Link href="/privacy">Privacy policy</Link></p>
      </div>
      <div className={styles.actions}>
        <button type="button" onClick={() => choose("denied")}>Decline</button>
        <button type="button" className={styles.accept} onClick={() => choose("granted")}>Accept</button>
      </div>
    </section>
  );
}
