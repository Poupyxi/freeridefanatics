"use client";

export interface CardRow { left: string; sub?: string; right?: string }
export interface CardSpec {
  eyebrow: string; title: string; subtitle?: string; rows: CardRow[]; footer: string; photoSrc?: string;
}

export const CARD_W = 1080;
export const CARD_H = 1350;

/** Résout une famille de police depuis une variable CSS (next/font renomme les familles). */
function cssFamily(varName: string, fallback: string): string {
  const probe = document.createElement("span");
  probe.style.fontFamily = `var(${varName}), ${fallback}`;
  document.body.appendChild(probe);
  const family = getComputedStyle(probe).fontFamily;
  probe.remove();
  return family || fallback;
}

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function fit(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string {
  if (ctx.measureText(text).width <= maxWidth) return text;
  let t = text;
  while (t.length > 1 && ctx.measureText(t + "…").width > maxWidth) t = t.slice(0, -1);
  return t + "…";
}

/** Dessine une carte partageable 1080×1350 aux couleurs du site. */
export async function drawCard(spec: CardSpec): Promise<HTMLCanvasElement> {
  await document.fonts?.ready;
  const head = cssFamily("--head", "sans-serif");
  const mono = cssFamily("--mono", "monospace");
  const body = cssFamily("--body", "sans-serif");

  const canvas = document.createElement("canvas");
  canvas.width = CARD_W; canvas.height = CARD_H;
  const ctx = canvas.getContext("2d")!;
  ctx.fillStyle = "#eae9e5"; ctx.fillRect(0, 0, CARD_W, CARD_H);

  let y = 72;
  const pad = 72;
  ctx.fillStyle = "#a9471e"; ctx.font = `700 26px ${mono}`; ctx.textBaseline = "alphabetic";
  ctx.fillText(spec.eyebrow.toUpperCase(), pad, y);
  y += 84;
  ctx.fillStyle = "#15161a"; ctx.font = `64px ${head}`;
  ctx.fillText(fit(ctx, spec.title.toUpperCase(), CARD_W - pad * 2), pad, y);
  if (spec.subtitle) { y += 44; ctx.fillStyle = "#5d6166"; ctx.font = `400 28px ${body}`; ctx.fillText(fit(ctx, spec.subtitle, CARD_W - pad * 2), pad, y); }
  y += 36;

  let rowsTop = y;
  if (spec.photoSrc) {
    const img = await loadImage(spec.photoSrc);
    if (img) {
      const size = 420;
      const side = Math.min(img.width, img.height);
      ctx.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, CARD_W - pad - size, y - 8, size, size);
      rowsTop = y;
    }
  }
  const textWidth = spec.photoSrc ? CARD_W - pad * 2 - 450 : CARD_W - pad * 2;
  const rowH = Math.min(78, Math.floor((CARD_H - 200 - rowsTop) / Math.max(spec.rows.length, 1)));
  spec.rows.forEach((r, i) => {
    const ry = rowsTop + i * rowH + 40;
    const wide = spec.photoSrc && ry < rowsTop + 440 ? textWidth : CARD_W - pad * 2;
    ctx.fillStyle = "rgba(21,22,26,.14)"; ctx.fillRect(pad, ry + 44, wide, 1);
    ctx.fillStyle = "#15161a"; ctx.font = `700 28px ${body}`;
    ctx.fillText(fit(ctx, r.left, wide - (r.right ? 150 : 0)), pad, ry);
    if (r.sub) { ctx.fillStyle = "#5d6166"; ctx.font = `400 20px ${mono}`; ctx.fillText(fit(ctx, r.sub.toUpperCase(), wide - 150), pad, ry + 30); }
    if (r.right) { ctx.fillStyle = "#a9471e"; ctx.font = `700 28px ${mono}`; ctx.textAlign = "right"; ctx.fillText(r.right, pad + wide, ry); ctx.textAlign = "left"; }
  });

  ctx.fillStyle = "#0d1013"; ctx.fillRect(0, CARD_H - 110, CARD_W, 110);
  ctx.fillStyle = "#fff"; ctx.font = `34px ${head}`; ctx.fillText("RIDERSFANATICS", pad, CARD_H - 48);
  ctx.fillStyle = "#f08a58"; ctx.font = `400 22px ${mono}`; ctx.textAlign = "right"; ctx.fillText(spec.footer, CARD_W - pad, CARD_H - 48); ctx.textAlign = "left";
  return canvas;
}

export const toBlob = (c: HTMLCanvasElement) => new Promise<Blob | null>((r) => c.toBlob(r, "image/png"));
