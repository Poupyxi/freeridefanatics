"use client";

/** Fiches rider servies par rider.php : navigation classique (pas de chargement Next). */
export default function RandomRider({ slugs, className }: { slugs: string[]; className?: string }) {
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- page PHP, pas une route Next
  const go = () => { location.href = `/riders/${slugs[Math.floor(Math.random() * slugs.length)]}`; };
  return (
    <button type="button" className={className} onClick={go}>
      Random rider
    </button>
  );
}
