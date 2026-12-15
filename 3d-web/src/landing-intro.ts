// Boot intro for the landing page: binary rain, then a 6502 listing that "assembles" the wordmark, then a blur-out.
// Plays on the first visit only (flag in localStorage), so Home / reloads go straight to the list. ?intro replays it,
// ?nointro and prefers-reduced-motion skip it. Click or any key skips it while it plays.
const WORDS = ['VIRTUAL', 'COMPUTER', 'MUSEUM']; // one row each
const MONO = `ui-monospace, 'JetBrains Mono', Menlo, Consolas, monospace`;
const PIXEL = `'VT323', ${MONO}`;

const CSS = `
.lpi { position: fixed; inset: 0; z-index: 30; background: #0a0b0d; display: flex; align-items: center; justify-content: center;
  transition: opacity .7s cubic-bezier(.2,0,0,1), filter .7s cubic-bezier(.2,0,0,1), transform .7s cubic-bezier(.2,0,0,1); }
.lpi.out { opacity: 0; filter: blur(14px); transform: scale(1.04); pointer-events: none; }
.lpi canvas { position: absolute; inset: 0; width: 100%; height: 100%; transition: opacity .6s; }
.lpi-stage { position: relative; width: min(680px, calc(100% - 32px)); display: flex; flex-direction: column; gap: 32px; align-items: center; }
.lpi-listing { position: relative; width: 100%; height: 188px; border-radius: 16px; overflow: hidden; opacity: 0; transition: opacity .4s;
  background: rgba(44,44,48,.72); -webkit-backdrop-filter: blur(18px) saturate(1.4); backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: inset 0 0 0 .5px rgba(255,255,255,.08), 0 1px 2px rgba(0,0,0,.3), 0 4px 16px rgba(0,0,0,.25);
  font: 400 13px/20px ${MONO}; color: #9ca3af;
  -webkit-mask-image: linear-gradient(to bottom, transparent 0, #000 28px); mask-image: linear-gradient(to bottom, transparent 0, #000 28px); }
.lpi-listing.on { opacity: 1; }
.lpi-lines { position: absolute; left: 20px; right: 20px; bottom: 16px; }
.lpi-ln { white-space: pre; }
.lpi-ln .a, .lpi-ln .c { color: #52525b; } .lpi-ln .b { color: #71717a; } .lpi-ln .m { color: #e8e8ed; } .lpi-ln .o { color: #5eb0ff; }
.lpi-ln.cur::after { content: ''; display: inline-block; width: 7px; height: 14px; margin-left: 4px; vertical-align: -2px; background: #4ade80; animation: lpi-blink 1s steps(1) infinite; }
.lpi-word { display: flex; flex-direction: column; gap: 14px; align-items: center; }
.lpi-row { display: flex; gap: clamp(2px, .8vw, 8px); justify-content: center; }
.lpi-ch { display: flex; flex-direction: column; align-items: center; gap: 8px; width: clamp(26px, 7vw, 54px); }
.lpi-g { font: 400 clamp(44px, 10vw, 84px)/1 ${PIXEL}; color: #2b2d31; transition: color .2s, filter .4s; }
.lpi-g { --crt: 74,255,128; --crt-dim: 30,150,70; }
/* lit letters get the same CRT phosphor as the page title: scanlines in the glyphs, glow, red/blue fringe, flicker */
.lpi-ch.lit .lpi-g { color: transparent; -webkit-background-clip: text; background-clip: text;
  background-image: repeating-linear-gradient(to bottom, rgb(var(--crt)) 0 2px, rgb(var(--crt-dim)) 2px 3px);
  filter: drop-shadow(-1px 0 rgba(255,40,90,.28)) drop-shadow(1px 0 rgba(40,140,255,.28)) drop-shadow(0 0 8px rgba(74,255,128,.55));
  animation: lpi-flicker 4s steps(1) infinite; }
.lpi-ch.flash .lpi-g { filter: drop-shadow(-1px 0 rgba(255,40,90,.28)) drop-shadow(1px 0 rgba(40,140,255,.28)) drop-shadow(0 0 20px rgba(74,255,128,.95)) brightness(1.7); }
.lpi-bits { font: 400 10px/12px ${MONO}; color: #3f3f46; letter-spacing: .08em; opacity: 0; transition: opacity .3s, color .3s; }
.lpi-bits.on { opacity: 1; color: #52525b; }
.lpi-hint { position: absolute; bottom: 24px; left: 0; right: 0; text-align: center; font: 400 11px ${MONO}; color: #52525b; }
@keyframes lpi-blink { 50% { opacity: 0; } }
@keyframes lpi-flicker { 0%, 100% { opacity: 1; } 41% { opacity: .93; } 42% { opacity: 1; } 77% { opacity: .96; } 78% { opacity: 1; } }
`;

const hex = (n: number, l: number) => n.toString(16).toUpperCase().padStart(l, '0');

/** Plays the intro; calls onDone when the page underneath may be revealed (on skip, immediately). */
export function playIntro(onDone: () => void): void {
  const KEY = 'computeum-intro-seen';
  let seen = false;
  try { seen = localStorage.getItem(KEY) === '1'; } catch { /* storage blocked: treat as first visit */ }
  if (location.search.includes('intro') && !location.search.includes('nointro')) seen = false; // ?intro replays it
  if (seen || location.search.includes('nointro') || matchMedia('(prefers-reduced-motion: reduce)').matches) { onDone(); return; }
  try { localStorage.setItem(KEY, '1'); } catch { /* ignore */ }

  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const intro = document.createElement('div');
  intro.className = 'lpi';
  intro.setAttribute('aria-hidden', 'true');
  intro.innerHTML = '<canvas></canvas><div class="lpi-stage"><div class="lpi-word"></div><div class="lpi-listing"><div class="lpi-lines"></div></div></div><div class="lpi-hint">press any key to skip</div>';
  document.body.appendChild(intro);

  const cv = intro.querySelector('canvas')!;
  const cx = cv.getContext('2d')!;
  const wordEl = intro.querySelector<HTMLElement>('.lpi-word')!;
  const listing = intro.querySelector<HTMLElement>('.lpi-listing')!;
  const linesEl = intro.querySelector<HTMLElement>('.lpi-lines')!;
  const LETTERS = WORDS.join('');
  const cols = WORDS.flatMap((w) => {
    const row = document.createElement('div');
    row.className = 'lpi-row';
    wordEl.appendChild(row);
    return [...w].map((ch) => {
      const d = document.createElement('div');
      d.className = 'lpi-ch';
      d.innerHTML = `<div class="lpi-g">_</div><div class="lpi-bits">${ch.charCodeAt(0).toString(2).padStart(8, '0')}</div>`;
      row.appendChild(d);
      return d;
    });
  });

  // Binary rain
  const FS = 16;
  let W = 0, H = 0, drops: number[] = [], raf = 0;
  const size = () => {
    const r = devicePixelRatio || 1;
    W = innerWidth; H = innerHeight;
    cv.width = W * r; cv.height = H * r;
    cx.setTransform(r, 0, 0, r, 0, 0);
    drops = Array.from({ length: Math.ceil(W / FS) }, () => -Math.random() * 40);
    cx.fillStyle = '#0a0b0d'; cx.fillRect(0, 0, W, H);
  };
  size();
  addEventListener('resize', size);
  const tick = () => {
    cx.fillStyle = 'rgba(10,11,13,.12)'; cx.fillRect(0, 0, W, H);
    cx.font = `${FS}px ${MONO}`;
    for (let i = 0; i < drops.length; i++) {
      const y = drops[i] * FS;
      if (y > 0) {
        cx.fillStyle = 'rgba(220,255,230,.9)'; cx.fillText(Math.random() < .5 ? '0' : '1', i * FS, y);
        cx.fillStyle = 'rgba(74,222,128,.45)'; cx.fillText(Math.random() < .5 ? '0' : '1', i * FS, y - FS);
      }
      drops[i] += .5;
      if (y > H && Math.random() > .975) drops[i] = -Math.random() * 20;
    }
    raf = requestAnimationFrame(tick);
  };
  tick();

  // Listing: one LDA/STA pair per letter; the letter lights up when its STA "executes".
  type Row = { html: string; run?: () => void };
  const rows: Row[] = [];
  let addr = 0x0600;
  const line = (bytes: number[], mn: string, op: string, cm: string, run?: () => void) => {
    const a = hex(addr, 4); addr += bytes.length;
    rows.push({ html: `<span class="a">${a}</span>  <span class="b">${bytes.map((b) => hex(b, 2)).join(' ').padEnd(8)}</span> <span class="m">${mn}</span> <span class="o">${op}</span>${cm ? `  <span class="c">; ${cm}</span>` : ''}`, run });
  };
  const lightLetter = (i: number, ch: string) => {
    const g = cols[i].querySelector<HTMLElement>('.lpi-g')!;
    let n = 0;
    cols[i].classList.add('lit');
    const iv = setInterval(() => {
      if (++n > 6) {
        clearInterval(iv);
        g.textContent = ch;
        cols[i].classList.add('flash');
        setTimeout(() => cols[i].classList.remove('flash'), 220);
        return;
      }
      g.textContent = '01#$%&'[Math.floor(Math.random() * 6)];
    }, 40);
  };
  rows.push({ html: '<span class="c">; museum.asm</span>' });
  rows.push({ html: '<span class="m">ORG</span> <span class="o">$0600</span>' });
  [...LETTERS].forEach((ch, i) => {
    const code = ch.charCodeAt(0);
    line([0xA9, code], 'LDA', `#$${hex(code, 2)}`, `'${ch}'`, () => cols[i].querySelector('.lpi-bits')!.classList.add('on'));
    line([0x8D, i, 0x04], 'STA', `$04${hex(i, 2)}`, '', () => lightLetter(i, ch));
  });
  line([0x60], 'RTS', '', 'ready');

  const timers: number[] = [];
  const at = (ms: number, fn: () => void) => { timers.push(window.setTimeout(fn, ms)); };
  let done = false;
  const exit = () => {
    if (done) return;
    done = true;
    timers.forEach(clearTimeout);
    removeEventListener('keydown', exit);
    intro.removeEventListener('click', exit);
    intro.classList.add('out');
    onDone();
    setTimeout(() => { cancelAnimationFrame(raf); removeEventListener('resize', size); intro.remove(); style.remove(); }, 800);
  };
  addEventListener('keydown', exit);
  intro.addEventListener('click', exit);

  at(900, () => listing.classList.add('on'));
  at(1300, () => { cv.style.opacity = '.35'; });
  let t = 1000;
  for (const r of rows) {
    at(t, () => {
      linesEl.querySelectorAll('.cur').forEach((e) => e.classList.remove('cur'));
      const d = document.createElement('div');
      d.className = 'lpi-ln cur';
      d.innerHTML = r.html;
      linesEl.appendChild(d);
      if (linesEl.children.length > 9) linesEl.firstChild!.remove();
      r.run?.();
    });
    t += r.run ? 75 : 110; // 21 letters: keep the listing about as long as before
  }
  at(t + 500, () => { cols.forEach((c, i) => setTimeout(() => c.classList.add('flash'), i * 20)); listing.classList.remove('on'); cv.style.opacity = '0'; });
  at(t + 1300, exit);
}
