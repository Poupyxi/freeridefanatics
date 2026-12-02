"use client";
import { useEffect, useRef, useState } from "react";
import { drawCard, toBlob, type CardSpec } from "@/lib/share-canvas";
import styles from "./ShareDialog.module.css";

interface Props { label: string; spec: CardSpec; filename: string; caption: string; url?: string; className?: string }

/** Bouton + modale : génère l'image sur demande (canvas), puis partage, télécharge ou copie. */
export default function ShareDialog({ label, spec, filename, caption, url, className }: Props) {
  const dlg = useRef<HTMLDialogElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [msg, setMsg] = useState("");

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  async function open() {
    dlg.current?.showModal();
    setMsg("");
    if (blob) return;
    const canvas = await drawCard(spec);
    const b = await toBlob(canvas);
    if (b) { setBlob(b); setPreview(URL.createObjectURL(b)); }
  }
  const link = () => url ?? location.href;
  async function share() {
    if (!blob) return;
    const file = new File([blob], filename, { type: "image/png" });
    try {
      if (navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], text: caption, url: link() });
      else if (navigator.share) await navigator.share({ text: caption, url: link() });
      else setMsg("Sharing is not available here — use Download or Copy.");
    } catch { /* annulé par l'utilisateur */ }
  }
  function download() {
    if (!blob) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = filename; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  async function copy(text: string, ok: string) {
    try { await navigator.clipboard.writeText(text); setMsg(ok); } catch { setMsg("Copy failed."); }
  }

  return (
    <>
      <button type="button" className={className ?? styles.trigger} onClick={open}>{label}</button>
      <dialog ref={dlg} className={styles.dialog} aria-label={label} onClick={(e) => { if (e.target === dlg.current) dlg.current?.close(); }}>
        <div className={styles.inner}>
          <button type="button" className={styles.close} onClick={() => dlg.current?.close()} aria-label="Close">×</button>
          <div className={styles.preview}>{preview ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={preview} alt={`${spec.title} share card`} /> : <p>Generating…</p>}</div>
          <div className={styles.actions}>
            <button className="btn btn-solid" onClick={share} disabled={!blob}>Share</button>
            <button onClick={download} disabled={!blob}>Download</button>
            <button onClick={() => copy(link(), "Link copied.")}>Copy link</button>
            <button onClick={() => copy(`${caption} ${link()}`, "Caption copied.")}>Copy caption</button>
          </div>
          <p role="status" className={styles.msg}>{msg}</p>
        </div>
      </dialog>
    </>
  );
}
