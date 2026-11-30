"use client";

/** Fiches rider servies par rider.php : navigation classique (pas de chargement Next). */
export default function RandomRider({ slugs, className, label = "Random rider" }: { slugs: string[]; className?: string; label?: string }) {
  const go = () => {
    if (!slugs.length) return;
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- page PHP, pas une route Next
    location.href = `/riders/${slugs[Math.floor(Math.random() * slugs.length)]}`;
  };
  return (
    <button type="button" className={className} onClick={go}>
      {label}
    </button>
  );
}
