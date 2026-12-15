// Credits page: third-party models, emulators, libraries and notices the site is required to show.
// Opened from the landing page footer, or directly at #credits. Keep the lists below in step with what
// ships: a new public/*.glb or emulator core needs an entry here (see models/<name>/credits.txt).

type Credit = { title: string; by: string; url?: string; license: string; licenseUrl?: string; note?: string };

const CC_BY = { license: 'CC BY 4.0', licenseUrl: 'https://creativecommons.org/licenses/by/4.0/' };
const CC_BY_NC = { license: 'CC BY-NC 4.0', licenseUrl: 'https://creativecommons.org/licenses/by-nc/4.0/' };
const CC_BY_NC_SA = { license: 'CC BY-NC-SA 4.0', licenseUrl: 'https://creativecommons.org/licenses/by-nc-sa/4.0/' };
const CC_BY_SA = { license: 'CC BY-SA 4.0', licenseUrl: 'https://creativecommons.org/licenses/by-sa/4.0/' };
const GPL2 = { license: 'GPL-2.0', licenseUrl: 'https://www.gnu.org/licenses/old-licenses/gpl-2.0.html' };
const GPL3 = { license: 'GPL-3.0', licenseUrl: 'https://www.gnu.org/licenses/gpl-3.0.html' };

const MODELS: Credit[] = [
  { title: 'Apple I', by: 'dnslv', url: 'https://skfb.ly/6Xo6v', ...CC_BY },
  { title: 'Apple II Computer', by: 'dark_igorek', url: 'https://skfb.ly/p9tEy', ...CC_BY },
  { title: 'Apple Lisa 2 computer', by: 'Museum of Engineering and Technology, Krakow', url: 'https://skfb.ly/otssM', ...CC_BY_NC_SA,
    note: 'The adapted model is shared under the same licence.' },
  { title: 'Macintosh 128K Computer (1984)', by: 'Daz', url: 'https://skfb.ly/6SLnE', ...CC_BY_NC },
  { title: '2009 - 2011 iMac, 27 inch', by: 'Ne0nGenisis', url: 'https://skfb.ly/6WOHR', ...CC_BY },
  { title: 'IPhone 1', by: 'Sketcher', url: 'https://skfb.ly/pnDSq', ...CC_BY },
  { title: 'iPhone 4', by: 'Sexy Dog', url: 'https://skfb.ly/onLnO', ...CC_BY },
  { title: 'iPad, model A1337 (photographs)', by: 'Raimond Spekking', url: 'https://commons.wikimedia.org/wiki/Category:IPad_(model_A1337)', ...CC_BY_SA,
    note: 'The Apple logo and "iPad" wordmark on the back of the iPad model are traced from these photographs; those meshes are shared under the same licence.' },
  { title: 'Commodore 64 || Computer (Full Pack)', by: 'dark_igorek', url: 'https://skfb.ly/oUKFx', ...CC_BY },
  { title: 'Commodore PET 2001', by: 'denisstephane', url: 'https://skfb.ly/otwEr', ...CC_BY },
  { title: 'Nintendo Game Boy (Original 1989)', by: 'Lokeig', url: 'https://skfb.ly/o8DRy', ...CC_BY_NC },
  { title: 'Sony PSP', by: 'Ilya Ostrovsky', url: 'https://skfb.ly/6CXrr', ...CC_BY },
  { title: 'Sony PVM-1341 || Sony Playstation', by: 'dark_igorek', url: 'https://skfb.ly/ptFWF', ...CC_BY },
  { title: 'PlayStation 2', by: 'Artem P', url: 'https://skfb.ly/outMz', ...CC_BY },
  { title: 'Radio Shack TRS-80 Model 1', by: 'denisstephane', url: 'https://skfb.ly/osLLA', ...CC_BY },
];

const ENVIRONMENTS: Credit[] = [
  { title: 'Original Backrooms', by: 'Huuxloc', url: 'https://skfb.ly/o9REH', ...CC_BY },
  { title: 'Studio Office Interior', by: 'Arun Babu', url: 'https://skfb.ly/6TFqn', ...CC_BY },
];

const SOFTWARE: Credit[] = [
  { title: 'DingusPPC', by: 'The DingusPPC team', url: 'https://github.com/dingusdev/dingusppc', ...GPL3,
    note: 'Runs the iMac G3 and iMac G4. Modified for WebAssembly.' },
  { title: '86Box', by: 'The 86Box team', url: 'https://github.com/86Box/86Box', ...GPL2,
    note: 'Runs the PCs. Modified for WebAssembly, with a JIT.' },
  { title: 'SwanStation', by: 'The SwanStation and DuckStation authors', url: 'https://github.com/libretro/swanstation', ...GPL3,
    note: 'Runs the PlayStation. Modified for WebAssembly.' },
  { title: 'PPSSPP', by: 'Henrik Rydgård and the PPSSPP team', url: 'https://www.ppsspp.org/', ...GPL2,
    note: 'Runs the PSP. Its libretro core, modified for WebAssembly (IR interpreter, software renderer).' },
  { title: 'PSPSDK cube sample', by: 'The PSPDEV team', url: 'https://github.com/pspdev/pspsdk', license: 'BSD',
    licenseUrl: 'https://github.com/pspdev/pspsdk/blob/master/LICENSE', note: 'The program the PSP runs.' },
  { title: 'OpenBIOS (PCSX-Redux)', by: 'The PCSX-Redux authors', url: 'https://pcsx-redux.consoledev.net/openbios/', license: 'MIT',
    licenseUrl: 'https://github.com/grumpycoders/pcsx-redux/blob/main/LICENSE', note: 'The PlayStation boot firmware, built into SwanStation.' },
  { title: 'Snow', by: 'twvd', url: 'https://github.com/twvd/snow', license: 'MIT',
    licenseUrl: 'https://github.com/twvd/snow/blob/master/LICENSE', note: 'Runs the Macintosh 128K.' },
  { title: 'Infinite Mac', by: 'Mihai Parparita', url: 'https://github.com/mihaip/infinite-mac', license: 'Apache-2.0',
    licenseUrl: 'https://www.apache.org/licenses/LICENSE-2.0', note: 'Source of the WebAssembly build of Snow and its browser integration.' },
  { title: 'IRIS', by: 'Dominik Behr (techomancer)', url: 'https://github.com/techomancer/iris', license: 'BSD-3-Clause',
    licenseUrl: 'https://github.com/techomancer/iris/blob/main/LICENSE', note: 'Runs the SGI Indigo2. Modified for WebAssembly.' },
  { title: 'iphone-1', by: 'kelindi', url: 'https://github.com/kelindi/iphone-1-emulator', ...GPL2,
    note: 'Runs the original iPhone. Derived from S5LBox.' },
  { title: 'three.js', by: 'three.js authors', url: 'https://threejs.org', license: 'MIT',
    licenseUrl: 'https://github.com/mrdoob/three.js/blob/dev/LICENSE', note: 'The 3D scene.' },
  { title: 'Draco', by: 'Google', url: 'https://github.com/google/draco', license: 'Apache-2.0',
    licenseUrl: 'https://www.apache.org/licenses/LICENSE-2.0', note: 'Decompresses the 3D models.' },
  { title: 'VT323', by: 'Peter Hull', url: 'https://fonts.google.com/specimen/VT323', license: 'OFL-1.1',
    licenseUrl: 'https://openfontlicense.org', note: 'The terminal font of the title.' },
];

const CSS = `
.cr { position: fixed; inset: 0; z-index: 30; overflow-y: auto; color: #1d1d1f; font: 14px -apple-system, system-ui, sans-serif;
  background: radial-gradient(1200px 700px at 50% -10%, #ffffff 0%, #eceef2 60%, #d9dadc 100%);
  transition: opacity .25s, visibility 0s .25s; }
.cr:not([data-hide]) { transition: opacity .25s; }
.cr[data-hide] { opacity: 0; visibility: hidden; pointer-events: none; }
.cr-in { max-width: 760px; margin: 0 auto; padding: max(40px, env(safe-area-inset-top)) 20px 64px; }
.cr-back { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 24px; padding: 7px 14px 7px 10px; border: 0; border-radius: 99px;
  font: inherit; font-weight: 600; color: #0a64d8; background: rgba(255,255,255,.72); cursor: pointer;
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 4px 16px rgba(0,0,0,.07); }
.cr-back:hover { background: #fff; }
.cr-back:focus-visible { outline: 3px solid #0a84ff; outline-offset: 2px; }
.cr h1 { margin: 0; font-size: clamp(28px, 5vw, 40px); font-weight: 700; letter-spacing: -.03em; }
.cr-lede { margin: 8px 0 8px; color: #6e6e73; font-size: 15px; line-height: 1.45; max-width: 60ch; }
.cr h2 { margin: 32px 4px 10px; font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
.cr-list { margin: 0; padding: 0; list-style: none; border-radius: 16px; overflow: hidden; background: rgba(255,255,255,.72);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 4px 16px rgba(0,0,0,.07); }
.cr-list li { display: grid; grid-template-columns: 1fr auto; gap: 2px 16px; padding: 12px 16px; }
.cr-list li + li { border-top: .5px solid rgba(0,0,0,.1); }
.cr-t { font-weight: 600; letter-spacing: -.01em; overflow-wrap: anywhere; }
.cr-by { grid-column: 1; color: #6e6e73; font-size: 13px; }
.cr-note { grid-column: 1; color: #6e6e73; font-size: 12.5px; }
.cr-lic { grid-column: 2; grid-row: 1 / span 3; align-self: center; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 600;
  white-space: nowrap; color: #3a3a3f; background: rgba(0,0,0,.06); text-decoration: none; }
a.cr-lic:hover { background: rgba(10,100,216,.12); color: #0a64d8; }
.cr a.cr-link { color: inherit; text-decoration: none; }
.cr a.cr-link:hover { color: #0a64d8; text-decoration: underline; }
.cr-p { margin: 0; padding: 14px 16px; border-radius: 16px; color: #3a3a3f; font-size: 13px; line-height: 1.5; background: rgba(255,255,255,.72);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 4px 16px rgba(0,0,0,.07); }
.cr-p + .cr-p { margin-top: 10px; }
@media (max-width: 480px) { .cr-list li { grid-template-columns: 1fr; } .cr-lic { grid-column: 1; grid-row: auto; justify-self: start; margin-top: 4px; } }
@media (prefers-reduced-motion: reduce) { .cr { transition: none !important; } }
`;

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!));

function list(items: Credit[]): string {
  return `<ul class="cr-list">${items.map((c) => {
    const title = c.url ? `<a class="cr-link" href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.title)}</a>` : esc(c.title);
    const lic = c.licenseUrl
      ? `<a class="cr-lic" href="${esc(c.licenseUrl)}" target="_blank" rel="noopener">${esc(c.license)}</a>`
      : `<span class="cr-lic">${esc(c.license)}</span>`;
    return `<li><span class="cr-t">${title}</span>${lic}<span class="cr-by">by ${esc(c.by)}</span>${c.note ? `<span class="cr-note">${esc(c.note)}</span>` : ''}</li>`;
  }).join('')}</ul>`;
}

export type Credits = { show(): void; hide(): void };

/** Builds the credits page (hidden). `#credits` in the address opens it; closing it clears the hash. */
export function initCredits(): Credits {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const root = document.createElement('section');
  root.className = 'cr';
  root.setAttribute('aria-label', 'Credits');
  root.setAttribute('data-hide', '');
  root.innerHTML = `<div class="cr-in">
    <button type="button" class="cr-back" aria-label="Back to machines"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M9 2 4 7l5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>Machines</button>
    <h1>Credits</h1>
    <p class="cr-lede">The Virtual Computer Museum is built on the work of many people. These are the models, emulators and libraries it uses, and the licences they are used under.</p>
    <h2>3D models</h2>${list(MODELS)}
    <h2>Environments</h2>${list(ENVIRONMENTS)}
    <p class="cr-p" style="margin-top:10px">Models have been modified for the web: optimised, re-textured, rescaled and in places rebuilt. Models licensed NonCommercial are shown here for non-commercial use only. Models not listed were made for the Virtual Computer Museum.</p>
    <h2>Emulators and libraries</h2>${list(SOFTWARE)}
    <p class="cr-p" style="margin-top:10px">The emulators are free software. Each link above leads to its source code and full licence text; the Virtual Computer Museum's modifications are available under the same licence.</p>
    <h2>Firmware, software and trademarks</h2>
    <p class="cr-p">The original ROMs, firmware and operating systems that the machines run, including Mac OS, iPhone OS, Windows 95 and the IBM, Compaq, MSI and Diamond BIOS and video ROMs, are the property of their respective copyright owners and are provided for historical preservation.</p>
    <p class="cr-p">Apple, Macintosh, iMac, Lisa, iPhone, Commodore, NeXT, Nintendo, Game Boy, Sony, PlayStation, PSP, Trinitron, IBM, Compaq, Radio Shack and TRS-80 are trademarks of their respective owners. The Virtual Computer Museum is an independent project and is not affiliated with or endorsed by any of them.</p>
  </div>`;
  document.body.appendChild(root);

  let returnFocus: HTMLElement | null = null;
  const back = root.querySelector<HTMLButtonElement>('.cr-back')!;
  const open = () => root.hasAttribute('data-hide') === false;
  const show = () => {
    if (open()) return;
    returnFocus = document.activeElement as HTMLElement | null;
    root.removeAttribute('data-hide');
    root.scrollTop = 0;
    back.focus({ preventScroll: true });
  };
  const hide = () => {
    if (!open()) return;
    root.setAttribute('data-hide', '');
    returnFocus?.focus({ preventScroll: true });
  };
  const sync = () => (location.hash === '#credits' ? show() : hide());
  const close = () => {
    if (location.hash === '#credits') history.pushState(null, '', location.pathname + location.search);
    hide();
  };

  back.addEventListener('click', close);
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && open()) { e.stopPropagation(); close(); } }, true);
  addEventListener('hashchange', sync);
  addEventListener('popstate', sync);
  sync();

  return {
    show() { if (location.hash !== '#credits') location.hash = 'credits'; else show(); },
    hide: close,
  };
}
