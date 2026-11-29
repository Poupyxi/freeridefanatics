"use client";
import { useRef } from "react";
import Picture from "./Picture";
import type { ImageSet } from "@/lib/images";
import styles from "./ZoomImage.module.css";

/** Vignette cliquable qui ouvre l'image en grand dans une modale (remplace equipment-lightbox.js). */
export default function ZoomImage({ image, alt, sizes }: { image: ImageSet; alt: string; sizes?: string }) {
  const dlg = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button type="button" className={styles.thumb} onClick={() => dlg.current?.showModal()} aria-label={`Enlarge ${alt}`}>
        <Picture image={image} alt={alt} sizes={sizes} />
      </button>
      <dialog ref={dlg} className={styles.dialog} aria-label={alt} onClick={() => dlg.current?.close()}>
        <button type="button" className={styles.close} aria-label="Close" onClick={() => dlg.current?.close()}>×</button>
        <Picture image={image} alt={alt} sizes="(max-width: 700px) 94vw, 600px" />
        <p>{alt}</p>
      </dialog>
    </>
  );
}
