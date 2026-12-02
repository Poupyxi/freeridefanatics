"use client";
import { useBodyClass } from "@/lib/body-class";

/** Ajoute une classe de page sur <body> depuis un composant serveur. */
export default function BodyClass({ name }: { name: string }) {
  useBodyClass(name);
  return null;
}
