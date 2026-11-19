// The exhibit card: the full story of a machine, opened from its placard (src/placard.ts), the
// options menu's "About this machine" or the I key.
//
// Real HTML, so it can be selected, searched and read by a screen reader. A glass panel docked to
// the right on a wide screen, a bottom sheet on a narrow one. Esc or the close button shuts it (so
// does a click on the scene, which main.ts handles); focus goes back to where it was.
import type { Exhibit } from './exhibits';
import type { Machine } from './machines';

const CSS = `
.xc-card { position: fixed; z-index: 6; top: calc(max(16px, env(safe-area-inset-top)) + 48px); right: max(16px, env(safe-area-inset-right)); bottom: max(16px, env(safe-area-inset-bottom));
  width: min(400px, calc(100vw - 32px)); box-sizing: border-box; overflow-y: auto; overscroll-behavior: contain; padding: 22px 24px 26px; border-radius: 26px;
  font: 14px/1.5 -apple-system, system-ui, sans-serif; color: #1d1d1f; background: rgba(250,250,252,.86);
  backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4); box-shadow: 0 10px 32px rgba(0,0,0,.18);
  animation: xc-in .38s cubic-bezier(.3,1.1,.5,1) both; outline: none; }
.xc-card[hidden] { display: none; }
@keyframes xc-in { from { opacity: 0; transform: translateX(24px); } to { opacity: 1; transform: none; } }
.xc-close { position: sticky; top: 0; float: right; width: 30px; height: 30px; margin: -6px -10px 0 8px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 50%;
  color: inherit; background: rgba(128,128,128,.18); cursor: pointer; }
.xc-close:hover { background: rgba(128,128,128,.3); }
.xc-close:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.xc-card h2 { margin: 0; font-size: 24px; line-height: 1.15; font-weight: 700; letter-spacing: -.015em; }
.xc-meta { margin: 4px 0 0; color: #6e6e73; font-size: 13px; }
.xc-tagline { margin: 10px 0 0; font-size: 16px; font-style: italic; }
.xc-card h3 { margin: 22px 0 6px; font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
.xc-card p { margin: 0 0 10px; }
.xc-card ul, .xc-card ol { margin: 0; padding-left: 18px; }
.xc-card li { margin: 0 0 6px; }
.xc-specs { width: 100%; border-collapse: collapse; font-size: 13px; }
.xc-specs th, .xc-specs td { padding: 5px 0; text-align: left; vertical-align: top; border-top: 1px solid rgba(128,128,128,.22); }
.xc-specs th { width: 38%; padding-right: 12px; font-weight: 500; color: #6e6e73; }
.xc-sources { font-size: 12.5px; }
.xc-card a { color: #0a64d8; text-decoration: none; }
.xc-card a:hover { text-decoration: underline; }
html[data-theme=dark] .xc-card { color: #f5f5f7; background: rgba(36,36,40,.86); }
html[data-theme=dark] :is(.xc-meta, .xc-card h3, .xc-specs th) { color: #98989f; }
html[data-theme=dark] .xc-card a { color: #5eb0ff; }
@media (max-width: 720px) {
  .xc-card { top: auto; left: max(8px, env(safe-area-inset-left)); right: max(8px, env(safe-area-inset-right)); bottom: max(8px, env(safe-area-inset-bottom));
    width: auto; max-height: 62vh; border-radius: 24px; animation-name: xc-up; }
  @keyframes xc-up { from { opacity: 0; transform: translateY(40px); } to { opacity: 1; transform: none; } }
}
@media (prefers-reduced-motion: reduce) { .xc-card { animation: none; } }
`;

let card: HTMLElement | null = null;
let closing: (() => void) | null = null;
let returnFocus: HTMLElement | null = null;
let style: HTMLStyleElement | null = null;

/** Whether the card is open. */
export function isExhibitCardOpen(): boolean { return !!card; }

/** The fraction of the canvas the card covers, and from which side (for framing the placard beside it). */
export function exhibitCardCover(): { side: 'right' | 'bottom'; fraction: number } {
  const narrow = matchMedia('(max-width: 720px)').matches;
  if (narrow) return { side: 'bottom', fraction: 0.62 };   // its max-height: the story is long enough to fill it
  return { side: 'right', fraction: Math.min(432, innerWidth - 32) / Math.max(1, innerWidth) };
}

/** Open the card for `machine` (closing any other). `onClose` runs when it is closed, however that happens. */
export function openExhibitCard(machine: Machine, exhibit: Exhibit, onClose?: () => void): void {
  closeExhibitCard();
  if (!style) { style = document.createElement('style'); style.textContent = CSS; document.head.appendChild(style); }
  returnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;

  const id = `xc-title-${machine.id}`;
  const close = el('button', { className: 'xc-close', type: 'button', title: 'Close' });
  close.setAttribute('aria-label', 'Close');
  close.innerHTML = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"/></svg>';
  close.addEventListener('click', () => closeExhibitCard());

  const section = (title: string, ...content: HTMLElement[]) => {
    const s = el('section');
    s.append(el('h3', { textContent: title }), ...content);
    return s;
  };
  const rows = (pairs: [string, string][]) => {
    const t = el('table', { className: 'xc-specs' });
    for (const [k, v] of pairs) {
      const tr = el('tr');
      tr.append(el('th', { scope: 'row', textContent: k }), el('td', { textContent: v }));
      t.append(tr);
    }
    return t;
  };
  const list = (tag: 'ul' | 'ol', items: HTMLElement[], className = '') => {
    const l = el(tag, { className });
    for (const i of items) { const li = el('li'); li.append(i); l.append(li); }
    return l;
  };

  const root = el('div', { className: 'xc-card', tabIndex: -1 });
  root.setAttribute('role', 'dialog');
  root.setAttribute('aria-labelledby', id);
  root.append(close,
    el('h2', { id, textContent: machine.name }),
    el('p', { className: 'xc-meta', textContent: `${exhibit.maker} · ${exhibit.released}` }),
    el('p', { className: 'xc-tagline', textContent: exhibit.tagline }));
  if (exhibit.story.length) root.append(section('Story', ...exhibit.story.map((t) => el('p', { textContent: t }))));
  if (exhibit.specs.length) root.append(section('Inside', rows(exhibit.specs)));
  if (exhibit.didYouKnow?.length) root.append(section('Did you know?', list('ul', exhibit.didYouKnow.map((t) => el('span', { textContent: t })))));
  if (exhibit.legacy) root.append(section('Legacy', el('p', { textContent: exhibit.legacy })));
  if (exhibit.sources.length) {
    root.append(section('Sources', list('ol', exhibit.sources.map((s) => el('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer', textContent: s.title })), 'xc-sources')));
  }

  // Esc closes it, before anything else sees the key (the iPhone takes Esc as its home button).
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== 'Escape' || e.defaultPrevented) return;
    e.stopPropagation();
    closeExhibitCard();
  };
  addEventListener('keydown', onKey, true);
  document.body.appendChild(root);
  card = root;
  root.focus({ preventScroll: true });
  closing = () => {
    removeEventListener('keydown', onKey, true);
    root.remove();
    onClose?.();
  };
}

/** Close the card if it is open (its `onClose` runs) and give focus back to where it was. */
export function closeExhibitCard(): void {
  if (!card) return;
  const done = closing;
  const hadFocus = card.contains(document.activeElement);
  card = closing = null;
  done?.();
  if (hadFocus && returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
  returnFocus = null;
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> = {}): HTMLElementTagNameMap[K] {
  return Object.assign(document.createElement(tag), props);
}
