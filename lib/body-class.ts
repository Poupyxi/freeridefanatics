"use client";
import { useEffect } from "react";

/** Classe de page sur <body> (le CSS d'origine cible .competition-detail-page, .standings-page…). */
export function useBodyClass(cls: string | null) {
  useEffect(() => {
    if (!cls) return;
    document.body.classList.add(cls);
    return () => document.body.classList.remove(cls);
  }, [cls]);
}
