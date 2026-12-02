"use client";
import { useEffect, useRef } from "react";
import { useBodyClass } from "@/lib/body-class";
import { toggleCompare, useCompare, type CompareItem } from "@/lib/compare-store";
import { compareMessage } from "@/components/compare/CompareTray";
import { useSeason } from "@/components/SeasonSwitch";
import { applyMeta, pinMeta } from "@/lib/spa-nav";

type Meta = { title: string; description: string };

/**
 * Page Equipment de la prod (annuaire ou catégorie, build.py), exportée par
 * pipeline/scripts/export_competition_pages.py. Ce composant rebranche les boutons
 * « Compare » (data-compare-product) sur la sélection du comparateur.
 */
export default function EquipmentProdPage({ html: summerHtml, winterHtml, metas }: { html: string; winterHtml?: string | null; metas?: { summer: Meta; winter: Meta } }) {
  useBodyClass("equipment-page");
  // Annuaire : version ski / snowboard de la prod (/winter/equipment) quand la bascule est sur l'hiver.
  const season = useSeason();
  const html = season === "winter" && winterHtml ? winterHtml : summerHtml;
  const root = useRef<HTMLDivElement>(null);
  // Annuaire : titre de la prod de la saison affichée (/equipment.html ou /winter/equipment.html).
  useEffect(() => {
    if (!metas) return;
    if (season !== "winter") { applyMeta({ ...metas.summer, canonical: "/equipment" }); return; }
    return pinMeta({ ...metas.winter, canonical: "/equipment" });
  }, [season, metas]);
  const selection = useCompare();

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    el.querySelectorAll(".reveal").forEach((x) => x.classList.add("in-view"));
    const onClick = (e: MouseEvent) => {
      const button = (e.target as Element).closest<HTMLButtonElement>("[data-compare-product]");
      if (!button) return;
      let item: CompareItem;
      try { item = JSON.parse(button.dataset.compareProduct ?? "{}"); } catch { return; }
      const result = toggleCompare(item);
      if (result === "full") compareMessage("Maximum reached: remove one product before adding another.", 4);
      if (result === "restarted") compareMessage(`New category started. Select another ${item.categoryLabel.toLowerCase()}.`, 1);
    };
    el.addEventListener("click", onClick);
    return () => el.removeEventListener("click", onClick);
  }, [html]);

  // État des boutons d'après la sélection (également modifiée depuis le panneau flottant).
  useEffect(() => {
    const ids = new Set(selection.map((x) => x.id));
    root.current?.querySelectorAll<HTMLButtonElement>("[data-compare-product]").forEach((button) => {
      let id = "";
      try { id = JSON.parse(button.dataset.compareProduct ?? "{}").id; } catch { /* fiche illisible */ }
      const on = ids.has(id);
      button.classList.toggle("is-selected", on);
      button.setAttribute("aria-pressed", String(on));
      button.textContent = on ? "Selected" : "Compare";
    });
  }, [selection, html]);

  return <div ref={root} className="prod-equipment-page" dangerouslySetInnerHTML={{ __html: html }} />;
}
