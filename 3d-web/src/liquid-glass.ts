// Liquid glass for the DOM overlays (switcher, environment picker, options menu, landing cards, hints),
// modelled on the iOS 26 look of https://uikit.even.how/ (its "Liquid Lens" and context menus):
//
//  - Lens refraction: along a bezel band at the rim, the backdrop is sampled from further inside, so the
//    background bends and smears at the edge like a glass bead. The displacement map is generated per
//    element from its real size and corner radius (a rounded-rect signed distance field), so the rim
//    follows the corners exactly, and fed to an SVG feDisplacementMap used as a backdrop-filter.
//  - Almost clear body (light blur and saturation), thin bright rim lit from the top left, soft inner glow.
//  - Menus are smoky: a darker tint, large radius, and they grow out of their button with a spring.
//
// Only Chromium accepts url() filters in backdrop-filter; elsewhere (Safari, Firefox) the refraction is
// skipped and the glass is the same blur, tint and rim without the bending.

const SURFACES = ['.ms-bar', '.ms-pop', '.env .env-btn', '.env-pop', '.opt-btn', '.opt-menu', '.hint-glass', '.xc-card', '.pcb'];
const REFRACTING = SURFACES.join(', ');
const sel = (suffix = '', list = SURFACES) => list.map((s) => s + suffix).join(',\n');

/** Bezel width in px for an element: wide on big panels, narrower on small controls. */
const bezelFor = (w: number, h: number) => Math.max(8, Math.min(22, Math.min(w, h) * 0.32));

/**
 * Lens displacement map for a w×h rounded rectangle: neutral grey (128) inside, and within `bezel` px of the
 * edge a vector pointing inward (red = x, green = y) that is strongest at the edge and eases to nothing.
 */
function lensMap(w: number, h: number, r: number, bezel: number): string {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d')!;
  const img = g.createImageData(w, h);
  const hw = w / 2, hh = h / 2;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const px = x + 0.5 - hw, py = y + 0.5 - hh;
      const qx = Math.abs(px) - (hw - r), qy = Math.abs(py) - (hh - r);
      const ox = Math.max(qx, 0), oy = Math.max(qy, 0);
      const outside = Math.hypot(ox, oy);
      const d = -(outside + Math.min(Math.max(qx, qy), 0) - r);      // distance in from the edge
      let R = 128, G = 128;
      if (d < bezel) {
        const t = Math.max(d, 0) / bezel;
        const m = Math.pow(1 - t, 2.4);                              // convex bead: steep at the very rim
        // Outward normal, flipped: sampling points inward.
        let nx: number, ny: number;
        if (outside > 0) { nx = (ox / outside) * Math.sign(px); ny = (oy / outside) * Math.sign(py); }
        else if (qx > qy) { nx = Math.sign(px); ny = 0; } else { nx = 0; ny = Math.sign(py); }
        R = 128 - 127 * nx * m; G = 128 - 127 * ny * m;
      }
      const o = (y * w + x) * 4;
      img.data[o] = R; img.data[o + 1] = G; img.data[o + 2] = 128; img.data[o + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return c.toDataURL('image/png');
}

type Lens = { img: SVGFEImageElement; disp: SVGFEDisplacementMapElement; key: string };
const NS = 'http://www.w3.org/2000/svg';

function initLenses(): void {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('width', '0'); svg.setAttribute('height', '0');
  svg.setAttribute('aria-hidden', 'true');
  svg.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
  document.body.appendChild(svg);

  const lenses = new WeakMap<Element, Lens>();
  let n = 0;
  const update = (el: HTMLElement) => {
    const lens = lenses.get(el);
    const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight);
    if (!lens || w < 4 || h < 4) return;
    const cs = getComputedStyle(el);
    const r = Math.min(parseFloat(cs.borderTopLeftRadius) || 0, w / 2, h / 2);
    const key = `${w}x${h}r${r}`;
    if (key === lens.key) return;
    lens.key = key;
    const bezel = bezelFor(w, h);
    lens.img.setAttribute('width', String(w)); lens.img.setAttribute('height', String(h));
    lens.img.setAttribute('href', lensMap(w, h, r, bezel));
    lens.disp.setAttribute('scale', String(Math.round(bezel * 1.9)));   // sample up to ~0.95 bezel inward
  };
  const ro = new ResizeObserver((entries) => entries.forEach((e) => update(e.target as HTMLElement)));
  const attach = (el: HTMLElement) => {
    if (lenses.has(el)) return;
    const id = `lg-lens-${n++}`;
    const f = document.createElementNS(NS, 'filter');
    f.setAttribute('id', id); f.setAttribute('x', '0'); f.setAttribute('y', '0');
    f.setAttribute('width', '100%'); f.setAttribute('height', '100%');
    f.setAttribute('color-interpolation-filters', 'sRGB');
    const img = document.createElementNS(NS, 'feImage') as SVGFEImageElement;
    img.setAttribute('x', '0'); img.setAttribute('y', '0'); img.setAttribute('result', 'map');
    img.setAttribute('preserveAspectRatio', 'none');
    const disp = document.createElementNS(NS, 'feDisplacementMap') as SVGFEDisplacementMapElement;
    disp.setAttribute('in', 'SourceGraphic'); disp.setAttribute('in2', 'map');
    disp.setAttribute('xChannelSelector', 'R'); disp.setAttribute('yChannelSelector', 'G');
    disp.setAttribute('scale', '0');
    f.append(img, disp); svg.appendChild(f);
    lenses.set(el, { img, disp, key: '' });
    el.style.setProperty('--lg-f', `url(#${id})`);
    ro.observe(el);
    update(el);
  };
  const scan = (root: ParentNode) => {
    if (root instanceof HTMLElement && root.matches(REFRACTING)) attach(root);
    root.querySelectorAll<HTMLElement>(REFRACTING).forEach(attach);
  };
  scan(document);
  new MutationObserver((muts) => {
    for (const m of muts) m.addedNodes.forEach((nd) => { if (nd instanceof HTMLElement) scan(nd); });
    for (const m of muts) if (m.type === 'attributes' && m.target instanceof HTMLElement && m.target.matches(REFRACTING)) attach(m.target);
  }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
}

const MENUS = ['.ms-pop', '.env-pop', '.opt-menu'];

const CSS = `
:root {
  --lg-tint: rgba(255,255,255,.12); --lg-tint-hover: rgba(255,255,255,.24); --lg-tint-open: rgba(255,255,255,.2);
  --lg-menu: rgba(250,250,252,.46);
  --lg-rim: rgba(255,255,255,.85); --lg-rim-soft: rgba(255,255,255,.35); --lg-glow: rgba(255,255,255,.2);
  --lg-shadow: rgba(20,30,50,.24);
  --lg-card: rgba(250,250,252,.7);
}
html[data-theme=dark] {
  --lg-tint: rgba(38,38,44,.3); --lg-tint-hover: rgba(80,80,90,.45); --lg-tint-open: rgba(44,44,50,.5);
  --lg-menu: rgba(30,30,34,.52);
  --lg-rim: rgba(255,255,255,.55); --lg-rim-soft: rgba(255,255,255,.18); --lg-glow: rgba(255,255,255,.07);
  --lg-shadow: rgba(0,0,0,.55);
  --lg-card: rgba(30,30,34,.72);
}

${sel('', [...SURFACES, '.lp-card'])} {
  background: var(--lg-tint) !important;
  -webkit-backdrop-filter: blur(5px) saturate(1.7) brightness(1.05) !important;
  backdrop-filter: blur(5px) saturate(1.7) brightness(1.05) !important;
  box-shadow:
    inset 1.5px 1.5px 0 -.5px var(--lg-rim),
    inset -1px -1px 0 -.5px var(--lg-rim-soft),
    inset 0 0 0 1px var(--lg-rim-soft),
    inset 0 0 22px 2px var(--lg-glow),
    0 2px 6px rgba(0,0,0,.06),
    0 12px 34px var(--lg-shadow) !important;
}
html[data-lg-refract] :is(${REFRACTING}) {
  -webkit-backdrop-filter: var(--lg-f, blur(0px)) blur(3px) saturate(1.7) brightness(1.05) !important;
  backdrop-filter: var(--lg-f, blur(0px)) blur(3px) saturate(1.7) brightness(1.05) !important;
}
${sel(':hover', ['.ms-bar', '.env .env-btn', '.opt-btn', '.hint-glass'])} { background: var(--lg-tint-hover) !important; }
.env[data-open] .env-btn { background: var(--lg-tint-open) !important; }

/* Menus: smoky glass, big radius (iOS 26 context menu). */
${MENUS.join(', ')} { background: var(--lg-menu) !important; }
.ms-pop { border-radius: 28px !important; }
.env-pop { border-radius: 24px !important; }
.opt-menu { border-radius: 22px !important; }
/* The exhibit card (exhibit-card.ts) and the PC parts picker (pc-build/picker.ts) are for reading: a denser tint than the menus, so long text stays legible. */
.xc-card, .pcb { background: var(--lg-card) !important; }

/* Text and icons sit on moving imagery: lift them a little off the glass. */
.ms-bar, .ms-pop, .env, .opt-menu, .lp-card { text-shadow: 0 0 8px rgba(255,255,255,.3); }
html[data-theme=dark] :is(.ms-bar, .ms-pop, .env, .opt-menu, .lp-card) { text-shadow: 0 1px 6px rgba(0,0,0,.45); }

/* Highlight only the hovered item; the menu panel itself keeps its tint. */
.ms-home:hover, .ms-title:hover, .ms[data-open] .ms-title, .ms-action:hover, .ms-action:focus-visible,
.env-item:hover, .env-item:focus-visible, .ms-tile:hover, .ms-tile:focus-visible, .opt-menu button:hover, .opt-menu button:focus-visible {
  background: rgba(255,255,255,.3) !important; box-shadow: inset 0 0 0 .5px rgba(255,255,255,.5) !important; outline: none !important;
}
html[data-theme=dark] :is(.ms-home:hover, .ms-title:hover, .ms[data-open] .ms-title, .ms-action:hover, .ms-action:focus-visible,
  .env-item:hover, .env-item:focus-visible, .ms-tile:hover, .ms-tile:focus-visible, .opt-menu button:hover, .opt-menu button:focus-visible) {
  background: rgba(255,255,255,.14) !important; box-shadow: inset 0 0 0 .5px rgba(255,255,255,.18) !important;
}
.ms-tile[aria-checked="true"] { background: rgba(10,132,255,.2) !important; }
.ms-tile .ico, .ms-cur, .lp-ico {
  background: linear-gradient(160deg, rgba(255,255,255,.7), rgba(255,255,255,.3)) !important;
  box-shadow: inset 1px 1px 0 rgba(255,255,255,.8), inset 0 0 0 .5px rgba(255,255,255,.4), 0 1px 3px rgba(0,0,0,.08) !important;
}
html[data-theme=dark] :is(.ms-tile .ico, .ms-cur, .lp-ico) {
  background: linear-gradient(160deg, rgba(255,255,255,.2), rgba(255,255,255,.06)) !important;
  box-shadow: inset 1px 1px 0 rgba(255,255,255,.3), inset 0 0 0 .5px rgba(255,255,255,.12) !important;
}
.ms-tile[aria-checked="true"] .ico, .lp-card:hover .lp-ico, .lp-card:focus-visible .lp-ico {
  background: linear-gradient(160deg, rgba(80,170,255,.95), rgba(10,100,216,.9)) !important;
  box-shadow: inset 1px 1px 0 rgba(255,255,255,.55), 0 2px 8px rgba(10,100,216,.4) !important;
}

/* ---- Motion: a menu grows out of its button (scale from the corner it hangs from) and settles with a soft spring. ---- */
html .ms-pop {
  transform: translate(-50%, 12px) scale(.3) !important; transform-origin: 50% 100%;
  transition: opacity .14s ease-in, transform .26s cubic-bezier(.5,0,.75,0), visibility 0s .26s !important;
}
html .ms-pop[data-show] {
  transform: translate(-50%, 0) scale(1) !important;
  transition: opacity .18s ease-out, transform .55s cubic-bezier(.3,1.25,.5,1) !important;
}
html .env-pop {
  transform: translate(-10px, 0) scale(.3) !important; transform-origin: 0 0;
  transition: opacity .14s ease-in, transform .26s cubic-bezier(.5,0,.75,0), visibility 0s .26s !important;
}
html .env-pop[data-show] {
  transform: translate(0, 0) scale(1) !important;
  transition: opacity .18s ease-out, transform .55s cubic-bezier(.3,1.25,.5,1) !important;
}
.opt-menu:not([hidden]) { transform-origin: 100% 0; animation: lg-grow .55s cubic-bezier(.3,1.25,.5,1) both; }
@keyframes lg-grow { 0% { opacity: 0; transform: scale(.25); } 30% { opacity: 1; } 100% { opacity: 1; transform: none; } }
/* Menu contents fade in a beat after the glass has opened. */
.ms-pop[data-show] > *, .env-pop[data-show] > *, .opt-menu:not([hidden]) > * { animation: lg-in .35s ease-out .12s both; }
@keyframes lg-in { from { opacity: 0; } to { opacity: 1; } }

/* Buttons squish and spring back. */
.env .env-btn, .opt-btn, .ms-home, .ms-title { transition: transform .45s cubic-bezier(.34,1.8,.5,1), background .2s !important; }
.env .env-btn:active, .opt-btn:active, .ms-home:active, .ms-title:active { transform: scale(.93); transition-duration: .1s !important; }
.ms-tile, .env-item, .ms-action { transition: transform .4s cubic-bezier(.34,1.8,.5,1), background .15s !important; }
.ms-tile:active, .env-item:active { transform: scale(.95); transition-duration: .08s !important; }

@media (prefers-reduced-motion: reduce) {
  html .ms-pop, html .env-pop, html .ms-pop[data-show], html .env-pop[data-show] { transition: opacity .15s !important; transform: none !important; }
  .opt-menu:not([hidden]), .ms-pop[data-show] > *, .env-pop[data-show] > *, .opt-menu:not([hidden]) > * { animation: none !important; }
}
@media (prefers-reduced-transparency: reduce) {
  ${sel('', [...SURFACES, '.lp-card'])} { -webkit-backdrop-filter: none !important; backdrop-filter: none !important; background: var(--cb-bg-hover, #fff) !important; }
}
`;

export function initLiquidGlass(): void {
  // url() filters in backdrop-filter work in Chromium only (Blink-based engines).
  const chromium = ((navigator as any).userAgentData?.brands?.some((b: { brand: string }) => b.brand === 'Chromium')) ?? false;
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  if (chromium) {
    document.documentElement.dataset.lgRefract = '';
    initLenses();
  }
}
