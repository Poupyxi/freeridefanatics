"use client";
import { usePathname } from "next/navigation";

/** Rouvre le choix analytics (affiché sur /privacy, comme sur l'ancien site). */
export default function ConsentLink({ className }: { className?: string }) {
  const path = usePathname();
  if (path !== "/privacy") return null;
  return <button type="button" className={className} onClick={() => window.dispatchEvent(new Event("rf:show-consent"))}>Analytics preferences</button>;
}
