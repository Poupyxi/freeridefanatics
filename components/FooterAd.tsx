"use client";
import { useEffect, useRef, useState } from "react";
import { hasAdConsent, isProductionHost, validAdIds, type TcData } from "@/lib/ads";
import styles from "./FooterAd.module.css";

interface Props { live: boolean; client: string; slot: string; preview: boolean }
type W = Window & {
  googlefc?: { callbackQueue?: unknown[]; showRevocationMessage?: () => void };
  __tcfapi?: (cmd: string, version: number, cb: (data: TcData, success: boolean) => void) => void;
  adsbygoogle?: unknown[];
};

/**
 * Emplacement manuel unique. Aucune requête AdSense sans consentement explicite (CMP Google/TCF) ;
 * le retrait du consentement recharge la page. Voir ADVERTISING.md.
 */
export default function FooterAd({ live, client, slot, preview }: Props) {
  const unit = useRef<HTMLModElement>(null);
  const [canRevoke, setCanRevoke] = useState(false);

  useEffect(() => {
    if (!live || !isProductionHost(location.hostname) || !validAdIds(client, slot)) return;
    const el = unit.current;
    const w = window as W;
    if (!el) return;
    let allowed = false, visible = false, loaded = false, requested = false, subscribed = false;

    const request = () => {
      if (!allowed || !visible || requested || !el.getBoundingClientRect().width) return;
      if (!loaded) {
        loaded = true;
        const s = document.createElement("script");
        s.async = true; s.crossOrigin = "anonymous";
        s.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${encodeURIComponent(client)}`;
        document.head.appendChild(s);
      }
      requested = true;
      (w.adsbygoogle = w.adsbygoogle || []).push({});
    };
    const subscribe = () => {
      if (subscribed || typeof w.__tcfapi !== "function") return;
      subscribed = true;
      setCanRevoke(typeof w.googlefc?.showRevocationMessage === "function");
      w.__tcfapi("addEventListener", 0, (data, success) => {
        if (success && data?.eventStatus === "cmpuishown") return; // ouvrir les préférences n'est pas un retrait
        allowed = hasAdConsent(data, success);
        if (!allowed && loaded) { el.replaceChildren(); location.reload(); return; }
        request();
      });
    };
    w.googlefc = w.googlefc || {};
    w.googlefc.callbackQueue = w.googlefc.callbackQueue || [];
    w.googlefc.callbackQueue.push({ CONSENT_API_READY: subscribe }, { CONSENT_DATA_READY: subscribe });
    subscribe();

    let observer: IntersectionObserver | undefined;
    if ("IntersectionObserver" in window) {
      observer = new IntersectionObserver((entries) => { visible = entries.some((e) => e.isIntersecting); request(); }, { rootMargin: "300px" });
      observer.observe(el);
    } else { visible = true; request(); }
    return () => observer?.disconnect();
  }, [live, client, slot]);

  if (preview) return <aside className={styles.preview} aria-label="Advertising preview"><span>Ad preview</span></aside>;
  if (!live) return null;
  return (
    <aside className={styles.wrap} aria-label="Advertisement">
      <ins ref={unit} className={`adsbygoogle ${styles.unit}`} style={{ display: "block" }} data-ad-client={client} data-ad-slot={slot} data-ad-format="auto" data-full-width-responsive="true" />
      {canRevoke && <button type="button" className={styles.prefs} onClick={() => (window as W).googlefc?.showRevocationMessage?.()}>Privacy and cookie settings</button>}
    </aside>
  );
}
