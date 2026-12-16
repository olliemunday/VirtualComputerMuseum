// Landing page: shown when the page opens without ?machine=. Every machine, either grouped by family into
// balanced columns (sorted by year) or as one timeline split by decade; choosing one hides the page and hands the machine to the scene.
import { FAMILIES, isListed, type Machine } from './machines';
import { initCredits, SOURCE_URL } from './credits';
import { platformBadges } from './platform';
import { getTheme, setTheme, onThemeChange } from './theme';
import { playIntro } from './landing-intro';

const CSS = `
.lp { position: fixed; inset: 0; z-index: 20; overflow-y: auto; color: #1d1d1f; font: 14px -apple-system, system-ui, sans-serif;
  background: radial-gradient(1200px 700px at 50% -10%, #ffffff 0%, #eceef2 60%, #d9dadc 100%);
  transition: opacity .35s, visibility 0s .35s; }
.lp[data-hide] { opacity: 0; visibility: hidden; pointer-events: none; }
.lp-in { max-width: 1100px; margin: 0 auto; padding: max(48px, env(safe-area-inset-top)) 20px 64px; }
.lp-head { display: flex; align-items: center; gap: 24px; margin-bottom: 32px; }
.lp-head > div:last-child { min-width: 0; }
.lp-logo { flex: none; width: 128px; height: 128px; perspective: 520px; }
@media (max-width: 560px) { .lp-head { flex-direction: column; align-items: flex-start; gap: 16px; } .lp-logo { width: 96px; height: 96px; } }
.lp[data-intro] .lp-in, .lp[data-intro] .lp-theme { opacity: 0; transform: translateY(8px); }
.lp-in, .lp-theme { transition: opacity .6s cubic-bezier(.2,0,0,1) .15s, transform .6s cubic-bezier(.2,0,0,1) .15s; }
.lp-logo-tilt { position: relative; width: 100%; height: 100%; transform-style: preserve-3d; will-change: transform; }
.lp-logo-tilt > * { position: absolute; inset: 0; width: 100%; height: 100%; }
/* layered mark: tile at the back, temple frame, monitor and prompt stacked forward for parallax */
.lp-logo-base { overflow: hidden; border-radius: 28px; background: linear-gradient(155deg, #2a3f6e 0%, #14213d 52%, #0b152b 100%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.2), inset 0 0 0 1px rgba(255,255,255,.06),
    var(--sx, 0px) var(--sy, 14px) 30px rgba(20,33,61,.35), 0 2px 4px rgba(0,0,0,.12); }
.lp-logo-glare { position: absolute; inset: 0; background: radial-gradient(120px circle at var(--gx, 35%) var(--gy, 20%), rgba(255,255,255,.28), transparent 65%); }
.lp-logo-l1 { transform: translateZ(14px); filter: drop-shadow(0 2px 2px rgba(0,0,0,.4)); }
.lp-logo-l2 { transform: translateZ(24px); filter: drop-shadow(0 3px 3px rgba(0,0,0,.45)); }
.lp-logo-l3 { transform: translateZ(32px); filter: drop-shadow(0 0 4px rgba(255,176,0,.7)); }
.lp-logo-cur { animation: lp-blink 1.1s steps(1) infinite; }
@keyframes lp-blink { 50% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .lp-logo-cur { animation: none; } }
.lp-theme { position: fixed; top: max(16px, env(safe-area-inset-top)); right: max(16px, env(safe-area-inset-right)); z-index: 1;
  display: grid; place-items: center; width: 38px; height: 38px; padding: 0; border: 0; border-radius: 50%; cursor: pointer; color: #3a3a3f;
  background: rgba(255,255,255,.78); box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 2px 8px rgba(0,0,0,.08); transition: background .15s, transform .15s; }
.lp-theme:hover { background: #fff; }
.lp-theme:active { transform: scale(.94); }
.lp-theme:focus-visible { outline: none; box-shadow: 0 0 0 3px #0a84ff; }
.lp-theme svg { width: 18px; height: 18px; }
@font-face { font-family: 'VT323'; src: url('/fonts/VT323-Regular.ttf') format('truetype'); font-display: swap; }
.lp h1 { margin: 0; font: 400 clamp(36px, 5vw, 60px)/1 'VT323', ui-monospace, Menlo, Consolas, monospace; }
/* terminal prompt "> Virtual Computer Museum_" with a CRT phosphor look: scanlines clipped to the glyphs, a glow, a faint red/blue fringe and a slight flicker */
.lp-word { --crt: 22,163,74; --crt-dim: 17,132,58; --crt-glow: rgba(34,197,94,.45); }
.lp-word, .lp-word::before, .lp-word::after { color: transparent; -webkit-background-clip: text; background-clip: text;
  background-image: repeating-linear-gradient(to bottom, rgb(var(--crt)) 0 2px, rgb(var(--crt-dim)) 2px 3px); }
.lp-word { filter: drop-shadow(-1px 0 rgba(255,40,90,.28)) drop-shadow(1px 0 rgba(40,140,255,.28)) drop-shadow(0 0 8px var(--crt-glow));
  animation: lp-flicker 4s steps(1) infinite; }
.lp-word::before { content: '>'; margin-right: .2em; }
.lp-word::after { content: '_'; margin-left: .06em; animation: lp-blink 1.1s steps(1) infinite; }
@keyframes lp-flicker { 0%, 100% { opacity: 1; } 41% { opacity: .93; } 42% { opacity: 1; } 77% { opacity: .96; } 78% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .lp-word, .lp-word::after { animation: none; } }
.lp-lede { margin: 8px 0 0; color: #6e6e73; font-size: 16px; line-height: 1.4; }
.lp-cols { column-width: 300px; column-gap: 20px; }
.lp-sec { break-inside: avoid; padding-bottom: 22px; }
.lp h2 { margin: 0 4px 8px; font-size: 12px; font-weight: 500; color: #6e6e73; }
.lp-grid { display: flex; flex-direction: column; border-radius: 14px; background: rgba(255,255,255,.78);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 2px 8px rgba(0,0,0,.05); }
.lp-grid { --glow: 10,132,255; }
/* live row highlight: fills the hovered row, with a glow that follows the pointer (--mx/--my set in JS) */
.lp-card::after { content: ''; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; opacity: 0; transition: opacity .2s;
  background: radial-gradient(200px circle at var(--mx, 50%) var(--my, 50%), rgba(var(--glow), .24), rgba(var(--glow), .09) 75%); }
.lp-card:hover::before, .lp-card:hover + .lp-card::before { opacity: 0; }
.lp-card:hover::after { opacity: 1; }
.lp-name, .lp-sub { position: relative; z-index: 1; }
.lp-card:first-child { border-radius: 14px 14px 0 0; }
.lp-card:last-child { border-radius: 0 0 14px 14px; }
.lp-card:only-child { border-radius: 14px; }
.lp-card { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 12px; height: 40px; padding: 0 16px; border: 0; cursor: pointer;
  font: inherit; color: inherit; text-align: left; background: none; -webkit-tap-highlight-color: transparent; transition: background .15s; }
.lp-card + .lp-card::before { content: ''; position: absolute; top: 0; left: 16px; right: 0; border-top: .5px solid rgba(0,0,0,.12); }
.lp-card:focus-visible { outline: none; }
.lp-card:focus-visible { box-shadow: inset 0 0 0 2px #0a84ff; }
.lp-card:active::after { background: rgba(var(--glow), .26); }
.lp-name { font-weight: 500; font-size: 15px; letter-spacing: -.01em; }
.lp-sub { font-size: 13px; color: #6e6e73; font-variant-numeric: tabular-nums; }
a.lp-card { text-decoration: none; }
.lp-foot { margin: 26px 0 0; text-align: center; font-size: 12.5px; color: #6e6e73; }
.lp-foot a { color: #0a64d8; text-decoration: none; font-weight: 500; }
.lp-foot a:hover { text-decoration: underline; }
@media (prefers-reduced-motion: reduce) { .lp, .lp-card, .tl-dot { transition: none !important; } }
.lp-views { display: inline-flex; gap: 2px; padding: 2px; margin: 0 0 20px; border-radius: 10px; background: rgba(0,0,0,.07); }
.lp-views button { padding: 5px 14px; border: 0; border-radius: 8px; font: inherit; font-size: 13px; font-weight: 500; color: #6e6e73; background: none; cursor: pointer; }
.lp-views button[aria-pressed=true] { color: #1d1d1f; background: #fff; box-shadow: 0 1px 2px rgba(0,0,0,.12); }
.lp-views button:focus-visible { outline: none; box-shadow: 0 0 0 2px #0a84ff; }
.lp[data-view=time] .lp-cols, .lp:not([data-view=time]) .lp-tl { display: none; }
/* timeline view: one list, oldest first, split by decade, with a rail and a dot per machine */
.lp-tl { position: relative; list-style: none; margin: 0 auto; padding: 0; max-width: 720px; --dot: #8e8e93; --dot-ring: #eceef2; }
.lp-tl::before { content: ''; position: absolute; top: 8px; bottom: 8px; left: 84px; width: 2px; border-radius: 1px; background: rgba(0,0,0,.14); }
.tl-dec { display: grid; grid-template-columns: 72px 26px 1fr; margin: 18px 0 4px; font-size: 12px; font-weight: 600; color: #6e6e73; }
.tl-dec:first-child { margin-top: 0; }
.tl-dec span { text-align: right; }
.tl-item { display: grid; grid-template-columns: 72px 26px 1fr; align-items: center; }
.tl-year { text-align: right; font-size: 13px; color: #6e6e73; font-variant-numeric: tabular-nums; }
.tl-dot { position: relative; justify-self: center; width: 10px; height: 10px; border-radius: 50%; background: var(--dot); box-shadow: 0 0 0 4px var(--dot-ring); transition: background .15s, transform .15s; }
.tl-item:hover .tl-dot, .tl-item:focus-within .tl-dot { background: #0a84ff; transform: scale(1.25); }
.tl-card { --glow: 10,132,255; position: relative; display: flex; align-items: center; justify-content: space-between; gap: 12px; height: 40px; margin: 3px 0; padding: 0 16px; border: 0; border-radius: 12px; overflow: hidden; cursor: pointer;
  font: inherit; color: inherit; text-align: left; text-decoration: none; background: rgba(255,255,255,.78); -webkit-tap-highlight-color: transparent; box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 2px 8px rgba(0,0,0,.05); }
.tl-card::after { content: ''; position: absolute; inset: 0; pointer-events: none; opacity: 0; transition: opacity .2s;
  background: radial-gradient(200px circle at var(--mx, 50%) var(--my, 50%), rgba(var(--glow), .24), rgba(var(--glow), .09) 75%); }
.tl-card:hover::after { opacity: 1; }
.tl-card:focus-visible { outline: none; box-shadow: 0 0 0 2px #0a84ff; }
.tl-card .lp-name, .tl-card .lp-sub { position: relative; z-index: 1; }
.tl-card .lp-sub { white-space: nowrap; }
@media (max-width: 480px) { .tl-item, .tl-dec { grid-template-columns: 52px 22px 1fr; } .lp-tl::before { left: 62px; } .tl-card .lp-sub { display: none; } }
html[data-theme=dark] .lp-views { background: rgba(255,255,255,.1); }
html[data-theme=dark] .lp-views button { color: #98989f; }
html[data-theme=dark] .lp-views button[aria-pressed=true] { color: #f5f5f7; background: rgba(255,255,255,.18); box-shadow: none; }
html[data-theme=dark] .lp-tl { --dot: #6e6e73; --dot-ring: #1f1f22; }
html[data-theme=dark] .lp-tl::before { background: rgba(255,255,255,.16); }
html[data-theme=dark] .tl-dec, html[data-theme=dark] .tl-year { color: #98989f; }
html[data-theme=dark] .tl-card { background: rgba(44,44,48,.78); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.08), 0 1px 2px rgba(0,0,0,.3); }
html[data-theme=dark] .tl-card .lp-sub { color: #98989f; }
html[data-theme=dark] .tl-card:focus-visible { box-shadow: inset 0 0 0 2px #0a84ff; }
`;

export type Landing = { show(): void; hide(): void };

export function initLanding(machines: Machine[], onPick: (m: Machine) => void): Landing {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const root = document.createElement('main');
  root.className = 'lp';
  root.innerHTML = `<div class="lp-in"><div class="lp-head"><div class="lp-logo" aria-hidden="true"><div class="lp-logo-tilt"><div class="lp-logo-base"><div class="lp-logo-glare"></div></div><svg class="lp-logo-l1" viewBox="0 0 200 200"><g fill="#f4efe6"><polygon points="100,28 168,68 32,68"/><rect x="32" y="74" width="136" height="9" rx="2"/><rect x="38" y="91" width="17" height="60" rx="3"/><rect x="145" y="91" width="17" height="60" rx="3"/><rect x="32" y="158" width="136" height="9" rx="2"/></g></svg><svg class="lp-logo-l2" viewBox="0 0 200 200"><rect x="62" y="91" width="76" height="60" rx="12" fill="#f4efe6"/><rect x="70" y="99" width="60" height="44" rx="6" fill="#0b1224"/></svg><svg class="lp-logo-l3" viewBox="0 0 200 200"><polyline points="79,108 90,119 79,130" fill="none" stroke="#ffb000" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><rect class="lp-logo-cur" x="97" y="126" width="19" height="6" rx="1.5" fill="#ffb000"/></svg></div></div><div><h1><span class="lp-word">Virtual Computer Museum</span></h1></div></div></div>`;
  const inner = root.firstElementChild as HTMLElement;

  // Light/dark toggle, top right; shares the setting with the scene's "Dark mode" menu item.
  const SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg>';
  const MOON = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20.3 14.6A8.5 8.5 0 0 1 9.4 3.7a8.5 8.5 0 1 0 10.9 10.9z"/></svg>';
  const themeBtn = document.createElement('button');
  themeBtn.type = 'button';
  themeBtn.className = 'lp-theme';
  themeBtn.addEventListener('click', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'));
  onThemeChange((t) => {
    themeBtn.innerHTML = t === 'dark' ? SUN : MOON;
    themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
    themeBtn.title = themeBtn.getAttribute('aria-label')!;
  });
  root.appendChild(themeBtn);
  const cols = document.createElement('div');
  cols.className = 'lp-cols';
  inner.appendChild(cols);

  for (const f of FAMILIES) {
    const list = machines.filter((m) => m.family === f.id && isListed(m)).sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity));
    if (!list.length) continue;
    const h = document.createElement('h2');
    h.textContent = f.name;
    const grid = document.createElement('div');
    grid.className = 'lp-grid';
    for (const m of list) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'lp-card';
      b.innerHTML = '<span class="lp-name"></span><span class="lp-sub"></span>';
      b.querySelector('.lp-name')!.textContent = m.name;
      b.querySelector('.lp-sub')!.textContent = m.year ? String(m.year) : m.build ? m.os : '';
      const badges = platformBadges(m);
      if (badges) b.querySelector('.lp-name')!.append(badges);
      b.addEventListener('click', () => onPick(m));
      grid.appendChild(b);
    }
    const sec = document.createElement('section');
    sec.className = 'lp-sec';
    sec.append(h, grid);
    cols.appendChild(sec);
  }
  // Exhibits: demonstrations rather than machines, each on its own page.
  {
    const h = document.createElement('h2');
    h.textContent = 'Exhibits';
    const grid = document.createElement('div');
    grid.className = 'lp-grid';
    for (const [href, name, year] of [['/punch-card.html', 'Punch cards', '1928']]) {
      const a = document.createElement('a');
      a.className = 'lp-card';
      a.href = href;
      a.innerHTML = '<span class="lp-name"></span><span class="lp-sub"></span>';
      a.querySelector('.lp-name')!.textContent = name;
      a.querySelector('.lp-sub')!.textContent = year;
      grid.appendChild(a);
    }
    const sec = document.createElement('section');
    sec.className = 'lp-sec';
    sec.append(h, grid);
    cols.appendChild(sec);
  }
  // Timeline view: the same machines in one list, oldest first. An undated machine goes last; the exhibit slots in by year.
  const tl = document.createElement('ol');
  tl.className = 'lp-tl';
  type Row = { year?: number; name: string; sub: string; el: HTMLElement; machine?: Machine };
  const rows: Row[] = machines.filter(isListed).map((m) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.addEventListener('click', () => onPick(m));
    return { year: m.year, name: m.name, sub: FAMILIES.find((f) => f.id === m.family)?.name ?? '', el: b, machine: m };
  });
  const ex = document.createElement('a');
  ex.href = '/punch-card.html';
  rows.push({ year: 1928, name: 'Punch cards', sub: 'Exhibit', el: ex });
  rows.sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity));
  let decade = -1;
  for (const r of rows) {
    const d = r.year === undefined ? -2 : Math.floor(r.year / 10) * 10;
    if (d !== decade) {
      decade = d;
      const h = document.createElement('li');
      h.className = 'tl-dec';
      h.innerHTML = '<span></span>';
      h.firstElementChild!.textContent = d === -2 ? 'Undated' : `${d}s`;
      tl.appendChild(h);
    }
    r.el.className = 'tl-card';
    r.el.innerHTML = '<span class="lp-name"></span><span class="lp-sub"></span>';
    r.el.querySelector('.lp-name')!.textContent = r.name;
    r.el.querySelector('.lp-sub')!.textContent = r.sub;
    const badges = r.machine && platformBadges(r.machine);
    if (badges) r.el.querySelector('.lp-name')!.append(badges);
    const li = document.createElement('li');
    li.className = 'tl-item';
    li.innerHTML = '<span class="tl-year"></span><span class="tl-dot"></span>';
    li.querySelector('.tl-year')!.textContent = r.year ? String(r.year) : '';
    li.appendChild(r.el);
    tl.appendChild(li);
  }
  inner.appendChild(tl);

  // View switch: groups (default) or timeline; the choice is remembered.
  const views = document.createElement('div');
  views.className = 'lp-views';
  views.setAttribute('role', 'group');
  views.setAttribute('aria-label', 'View');
  const setView = (v: 'grid' | 'time', save = true) => {
    root.dataset.view = v;
    for (const b of views.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === v));
    if (save) try { localStorage.setItem('computeum-landing-view', v); } catch { /* ignore */ }
  };
  for (const [v, label] of [['grid', 'Groups'], ['time', 'Timeline']] as const) {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.v = v;
    b.textContent = label;
    b.addEventListener('click', () => setView(v));
    views.appendChild(b);
  }
  inner.insertBefore(views, cols);
  let saved: string | null = null;
  try { saved = localStorage.getItem('computeum-landing-view'); } catch { /* ignore */ }
  setView(saved === 'time' ? 'time' : 'grid', false);

  // Row highlight: the hovered row's glow follows the pointer.
  const glow = (e: PointerEvent) => {
    const card = (e.target as Element).closest<HTMLElement>('.lp-card, .tl-card');
    if (!card || e.pointerType !== 'mouse') return;
    const r = card.getBoundingClientRect();
    card.style.setProperty('--mx', `${e.clientX - r.left}px`);
    card.style.setProperty('--my', `${e.clientY - r.top}px`);
  };
  cols.addEventListener('pointermove', glow);
  tl.addEventListener('pointermove', glow);

  // Logo tilt: the layered mark turns to face the pointer anywhere on the page, eased each frame.
  const logo = root.querySelector<HTMLElement>('.lp-logo')!;
  const tilt = logo.firstElementChild as HTMLElement;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  let tx = 0, ty = 0, cx = 0, cy = 0, logoRaf = 0;
  const step = () => {
    cx += (tx - cx) * 0.12; cy += (ty - cy) * 0.12;
    const MAX = 22;
    tilt.style.transform = `rotateX(${(-cy * MAX).toFixed(2)}deg) rotateY(${(cx * MAX).toFixed(2)}deg)`;
    tilt.style.setProperty('--gx', `${35 + cx * 35}%`);
    tilt.style.setProperty('--gy', `${20 + cy * 30}%`);
    tilt.style.setProperty('--sx', `${(-cx * 12).toFixed(1)}px`);
    tilt.style.setProperty('--sy', `${(14 - cy * 8).toFixed(1)}px`);
    logoRaf = Math.abs(tx - cx) + Math.abs(ty - cy) > 0.001 ? requestAnimationFrame(step) : 0;
  };
  const aim = (x: number, y: number) => {
    if (still.matches) return;
    const r = logo.getBoundingClientRect();
    const clamp = (v: number) => Math.max(-1, Math.min(1, v));
    tx = clamp((x - (r.left + r.width / 2)) / (innerWidth / 2));
    ty = clamp((y - (r.top + r.height / 2)) / (innerHeight / 2));
    if (!logoRaf) logoRaf = requestAnimationFrame(step);
  };
  root.addEventListener('pointermove', (e) => aim(e.clientX, e.clientY));
  root.addEventListener('pointerleave', () => { tx = ty = 0; if (!logoRaf) logoRaf = requestAnimationFrame(step); });

  const foot = document.createElement('footer');
  foot.className = 'lp-foot';
  foot.innerHTML = `<a href="#credits">Credits and licences</a> · <a href="${SOURCE_URL}" target="_blank" rel="noopener">Source code</a>`;
  inner.appendChild(foot);
  initCredits();
  document.body.appendChild(root);
  root.setAttribute('data-hide', '');

  let introPlayed = false;
  return {
    show() {
      root.removeAttribute('data-hide');
      root.scrollTop = 0;
      if (!introPlayed) {
        introPlayed = true;
        let fromHome = false;
        try { fromHome = sessionStorage.getItem('computeum-from-home') === '1'; sessionStorage.removeItem('computeum-from-home'); } catch { /* ignore */ }
        root.setAttribute('data-intro', '');
        // Arriving from the scene's Home button: skip the intro and just let the page rise in.
        if (fromHome) requestAnimationFrame(() => requestAnimationFrame(() => root.removeAttribute('data-intro')));
        else playIntro(() => root.removeAttribute('data-intro'));
      }
    },
    hide() { root.setAttribute('data-hide', ''); },
  };
}
