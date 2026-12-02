"use client";
import { toggleCompare, useCompare, MAX_COMPARE, type CompareItem } from "@/lib/compare-store";
import styles from "./CompareButton.module.css";

export default function CompareButton({ item }: { item: CompareItem }) {
  const sel = useCompare();
  const on = sel.some((x) => x.id === item.id);
  return (
    <button type="button" className={styles.btn} aria-pressed={on} disabled={!on && sel.length >= MAX_COMPARE && sel[0]?.category === item.category} onClick={() => toggleCompare(item)}>
      {on ? "✓ Added" : "+ Compare"}
    </button>
  );
}
