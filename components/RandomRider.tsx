"use client";
import { useRouter } from "next/navigation";

export default function RandomRider({ slugs, className }: { slugs: string[]; className?: string }) {
  const router = useRouter();
  return (
    <button type="button" className={className} onClick={() => router.push(`/riders/${slugs[Math.floor(Math.random() * slugs.length)]}`)}>
      Random rider
    </button>
  );
}
