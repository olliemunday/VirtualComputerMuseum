// Label drawing for media items, on a plain canvas (no WebGL): the 3D label texture (later phases) and the library
// panel's thumbnails share it. User text goes through fillText only, never HTML. Shapes come from kinds.ts.
import { kindDef } from './kinds';
import type { MediaItem } from './types';

const FONT = '-apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif';
const HAND = '"Marker Felt", "Comic Sans MS", "Segoe Print", ' + FONT;

/** Splits `text` into at most `maxLines` lines that fit `maxW`, shrinking the font down to `minPx`. */
export function fitText(ctx: CanvasRenderingContext2D, text: string, maxW: number, maxH: number, maxLines = 2, family = FONT, minPx = 9): { lines: string[]; px: number } {
  const words = text.trim().split(/\s+/).filter(Boolean);
  for (let px = Math.floor(maxH / Math.min(maxLines, Math.max(1, words.length)) / 1.2); px >= minPx; px--) {
    ctx.font = `600 ${px}px ${family}`;
    const lines: string[] = [];
    let line = '';
    for (const w of words) {
      const next = line ? `${line} ${w}` : w;
      if (ctx.measureText(next).width <= maxW) line = next;
      else { if (line) lines.push(line); line = w; }
    }
    if (line) lines.push(line);
    if (lines.length <= maxLines && lines.every((l) => ctx.measureText(l).width <= maxW) && lines.length * px * 1.2 <= maxH) return { lines, px };
  }
  // Too long even at the smallest size: cut with an ellipsis.
  ctx.font = `600 ${minPx}px ${family}`;
  let cut = text;
  while (cut.length > 1 && ctx.measureText(`${cut}…`).width > maxW) cut = cut.slice(0, -1);
  return { lines: [`${cut}…`], px: minPx };
}

function drawLines(ctx: CanvasRenderingContext2D, lines: string[], px: number, cx: number, cy: number) {
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const lh = px * 1.2;
  lines.forEach((l, i) => ctx.fillText(l, cx, cy + (i - (lines.length - 1) / 2) * lh));
}

const labelText = (item: MediaItem) => item.look.labelText?.trim() || item.name;
const DISC = { silver: ['#f2f3f5', '#c9ccd2'], gold: ['#f6e7b0', '#cfa94a'], black: ['#3a3a3e', '#141416'] } as const;

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
}

/** A small picture of the item (panel grid), `size` CSS pixels square. */
export function drawThumbnail(item: MediaItem, size = 88, dpr = Math.min(2, globalThis.devicePixelRatio || 1)): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = c.height = Math.round(size * dpr);
  c.style.width = c.style.height = `${size}px`;
  const ctx = c.getContext('2d')!;
  ctx.scale(dpr, dpr);
  const s = size;
  const def = kindDef(item.kind);
  const shell = item.look.shell ?? def?.look.shell ?? '#2e2e32';
  const label = item.look.label ?? def?.look.label ?? '#ffffff';
  ctx.fillStyle = label;
  switch (def?.shape) {
    case 'disc': {
      const [hi, lo] = DISC[item.look.disc ?? 'silver'];
      const g = ctx.createLinearGradient(0, 0, s, s);
      g.addColorStop(0, hi); g.addColorStop(1, lo);
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(s / 2, s / 2, s * 0.46, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = label;
      ctx.beginPath(); ctx.arc(s / 2, s / 2, s * 0.4, 0, Math.PI * 2); ctx.arc(s / 2, s / 2, s * 0.15, 0, Math.PI * 2, true); ctx.fill();
      ctx.fillStyle = 'rgba(0,0,0,.12)';
      ctx.beginPath(); ctx.arc(s / 2, s / 2, s * 0.15, 0, Math.PI * 2); ctx.arc(s / 2, s / 2, s * 0.07, 0, Math.PI * 2, true); ctx.fill();
      ctx.fillStyle = '#1d1d1f';
      const t = fitText(ctx, labelText(item), s * 0.5, s * 0.2, 2);
      drawLines(ctx, t.lines, t.px, s / 2, s * 0.29);
      break;
    }
    case 'hdd': {   // a 3.5" drive seen from above: case, platter, arm, label
      ctx.fillStyle = shell; roundRect(ctx, s * 0.08, s * 0.1, s * 0.84, s * 0.8, s * 0.05); ctx.fill();
      ctx.fillStyle = '#2b2d33'; ctx.beginPath(); ctx.arc(s * 0.42, s * 0.5, s * 0.27, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#c9ccd2'; ctx.beginPath(); ctx.arc(s * 0.42, s * 0.5, s * 0.23, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = shell; ctx.beginPath(); ctx.arc(s * 0.42, s * 0.5, s * 0.06, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = '#4a4c52'; ctx.lineWidth = s * 0.025; ctx.beginPath(); ctx.moveTo(s * 0.8, s * 0.2); ctx.lineTo(s * 0.5, s * 0.46); ctx.stroke();
      ctx.fillStyle = label; roundRect(ctx, s * 0.14, s * 0.78, s * 0.72, s * 0.1, s * 0.02); ctx.fill();
      ctx.fillStyle = '#1d1d1f';
      const t = fitText(ctx, labelText(item), s * 0.66, s * 0.08, 1, HAND);
      drawLines(ctx, t.lines, t.px, s / 2, s * 0.83);
      break;
    }
    case 'cassette': {
      ctx.fillStyle = shell; roundRect(ctx, s * 0.04, s * 0.2, s * 0.92, s * 0.6, s * 0.05); ctx.fill();
      ctx.fillStyle = label; roundRect(ctx, s * 0.1, s * 0.25, s * 0.8, s * 0.32, s * 0.03); ctx.fill();
      ctx.fillStyle = '#1d1d1f';
      ctx.beginPath(); ctx.arc(s * 0.33, s * 0.47, s * 0.06, 0, Math.PI * 2); ctx.arc(s * 0.67, s * 0.47, s * 0.06, 0, Math.PI * 2); ctx.fill();
      const t = fitText(ctx, labelText(item), s * 0.72, s * 0.12, 1, HAND);
      drawLines(ctx, t.lines, t.px, s / 2, s * 0.32);
      break;
    }
    case 'floppy-5.25': {
      ctx.fillStyle = shell; ctx.fillRect(s * 0.06, s * 0.06, s * 0.88, s * 0.88);
      ctx.fillStyle = '#6b5a45';
      ctx.beginPath(); ctx.arc(s / 2, s / 2, s * 0.13, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = shell; ctx.beginPath(); ctx.arc(s / 2, s / 2, s * 0.07, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#6b5a45'; roundRect(ctx, s * 0.44, s * 0.66, s * 0.12, s * 0.24, s * 0.05); ctx.fill();
      ctx.fillStyle = label; ctx.fillRect(s * 0.12, s * 0.1, s * 0.76, s * 0.22);
      ctx.fillStyle = '#1d1d1f';
      const t = fitText(ctx, labelText(item), s * 0.7, s * 0.2, 2, HAND);
      drawLines(ctx, t.lines, t.px, s / 2, s * 0.21);
      break;
    }
    default: {   // 3.5" floppy
      ctx.fillStyle = shell; roundRect(ctx, s * 0.08, s * 0.06, s * 0.84, s * 0.88, s * 0.04); ctx.fill();
      ctx.fillStyle = '#b9bcc2'; ctx.fillRect(s * 0.28, s * 0.06, s * 0.44, s * 0.28);   // shutter
      ctx.fillStyle = shell; ctx.fillRect(s * 0.52, s * 0.1, s * 0.1, s * 0.2);
      ctx.fillStyle = label; roundRect(ctx, s * 0.16, s * 0.44, s * 0.68, s * 0.46, s * 0.02); ctx.fill();
      ctx.fillStyle = '#1d1d1f';
      const t = fitText(ctx, labelText(item), s * 0.6, s * 0.4, 2, HAND);
      drawLines(ctx, t.lines, t.px, s / 2, s * 0.67);
    }
  }
  return c;
}

/**
 * Label canvas size per shape, matching the 3D label's aspect (media/item.ts): the 3.5" label is 70 x 54 mm, the
 * 5.25" label strip about 120 x 31 mm, a disc face is square, a tape label 2:1.
 */
export function labelSize(shape: string | undefined): { w: number; h: number } {
  switch (shape) {
    case 'disc': return { w: 512, h: 512 };
    case 'floppy-5.25': return { w: 512, h: 132 };
    case 'cassette': return { w: 512, h: 256 };
    default: return { w: 512, h: 394 };   // 3.5"
  }
}

/**
 * The label texture for the 3D item (sized by labelSize): a disc face is a ring (the centre stays clear, so the
 * clear hub shows through). Wait for document.fonts.ready before the first draw.
 */
export function drawLabel(item: MediaItem): HTMLCanvasElement {
  const def = kindDef(item.kind);
  const disc = def?.shape === 'disc';
  const { w, h } = labelSize(def?.shape);
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = item.look.label ?? def?.look.label ?? '#ffffff';
  if (disc) {
    // 256 px = 60 mm (cd-1.glb's label face runs from the clear hub at 19.5 mm to the edge). Printed from 21.5 to
    // 58 mm, as on a real disc: the clear canvas inside and outside is cut away, so the silver data layer shows
    // through there (a mirror band round the hub and a thin bright rim).
    ctx.beginPath(); ctx.arc(256, 256, 247, 0, Math.PI * 2); ctx.arc(256, 256, 92, 0, Math.PI * 2, true); ctx.fill();
    ctx.fillStyle = '#1d1d1f';
    const t = fitText(ctx, labelText(item), 300, 120, 2, FONT, 14);
    drawLines(ctx, t.lines, t.px, 256, 140);
  } else {
    ctx.fillRect(0, 0, w, h);
    // Ruled lines, as on a real floppy label.
    ctx.strokeStyle = 'rgba(70,90,160,.22)';
    ctx.lineWidth = 2;
    for (let y = h * 0.3; y < h - 6; y += Math.max(26, h / 7)) { ctx.beginPath(); ctx.moveTo(12, y); ctx.lineTo(w - 12, y); ctx.stroke(); }
    ctx.fillStyle = '#1d1d1f';
    const from = item.from?.trim();
    if (from && !item.look.labelText?.trim() && h > w * 0.5) {
      // From an object (a package's disk): what it came from in small type on top, the disk's own name below.
      const top = fitText(ctx, from, w * 0.88, h * 0.2, 1, HAND, 12);
      ctx.fillStyle = '#4a4d55';
      drawLines(ctx, top.lines, top.px, w / 2, h * 0.2);
      const t = fitText(ctx, labelText(item), w * 0.9, h * 0.46, 2, HAND, 14);
      drawLines(ctx, t.lines, t.px, w / 2, h * 0.62);
    } else {
      const t = fitText(ctx, labelText(item), w * 0.9, h * 0.78, 2, HAND, 14);
      drawLines(ctx, t.lines, t.px, w / 2, h / 2);
    }
  }
  return c;
}
