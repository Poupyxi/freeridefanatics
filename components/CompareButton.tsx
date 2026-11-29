"use client";
import { toggleCompare, useCompare, MAX_COMPARE } from "@/lib/compare-store";
import styles from "./CompareButton.module.css";

export default function CompareButton({ id }: { id: string }) {
  const sel = useCompare();
  const on = sel.includes(id);
  return (
    <button type="button" className={styles.btn} aria-pressed={on} disabled={!on && sel.length >= MAX_COMPARE} onClick={() => toggleCompare(id)}>
      {on ? "✓ Added" : "+ Compare"}
    </button>
  );
}
