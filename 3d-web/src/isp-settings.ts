// Settings > Network: where the museum ISP's dial-up line (1-800-555-0190, server/src/isp.rs) sends web traffic, and how
// fast the line runs. Desktop app only (the ISP lives in its server). Kept in localStorage and sent to the server at
// start-up and on every change; a call already connected follows them from its next web request. The TheOldNet login
// is kept here too, so a new one (if TheOldNet changes it) can be typed in without a new build.
import { nativeStore } from './vm/native';
import type { SettingsMenu } from './settings-menu';

export type IspRoute = 'protoweb' | 'oldnet' | 'internet';
type IspSettings = { route: IspRoute; year: number; bps: number; oldnetUser: string; oldnetPass: string };

const KEY = 'isp-settings';
// TheOldNet's proxy wants a login; this is the shared one it publishes at https://theoldnet.com/docs/httpproxy. It
// "may change in the future", so Settings > Network can set another.
const OLDNET_LOGIN = { oldnetUser: 'theoldnet', oldnetPass: 'esa8VaiG' };
const DEFAULTS: IspSettings = { route: 'protoweb', year: 1998, bps: 33600, ...OLDNET_LOGIN };
const ROUTES: [IspRoute, string][] = [
  ['protoweb', 'Protoweb (rebuilt 1990s web)'],
  ['oldnet', 'TheOldNet (Wayback Machine)'],
  ['internet', 'Live Internet'],
];
const YEARS = [1996, 1997, 1998, 1999, 2000, 2001, 2003, 2005];
const SPEEDS: [number, string][] = [[14400, '14.4k'], [28800, '28.8k'], [33600, '33.6k'], [56000, '56k'], [0, 'No limit']];

function load(): IspSettings {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? 'null') as Partial<IspSettings> | null;
    if (s) return {
      route: ROUTES.some(([r]) => r === s.route) ? s.route! : DEFAULTS.route,
      year: YEARS.includes(Number(s.year)) ? Number(s.year) : DEFAULTS.year,
      bps: SPEEDS.some(([b]) => b === s.bps) ? Number(s.bps) : DEFAULTS.bps,
      oldnetUser: typeof s.oldnetUser === 'string' ? s.oldnetUser : DEFAULTS.oldnetUser,
      oldnetPass: typeof s.oldnetPass === 'string' ? s.oldnetPass : DEFAULTS.oldnetPass,
    };
  } catch { /* storage unavailable or corrupt */ }
  return { ...DEFAULTS };
}

let current = load();

/** Sends the settings to the desktop app's server. Does nothing on the website. */
function push() {
  const store = nativeStore();
  if (!store) return;
  const q = new URLSearchParams({
    route: current.route, year: String(current.year), bps: String(current.bps), user: current.oldnetUser, pass: current.oldnetPass,
  });
  fetch(`${location.origin}/native/net/isp?${q}`, { method: 'POST', headers: { 'X-Computeum-Token': store.token } })
    .catch((e) => console.warn('[isp] settings not sent:', e));
}

function set(change: Partial<IspSettings>) {
  current = { ...current, ...change };
  try { localStorage.setItem(KEY, JSON.stringify(current)); } catch { /* kept for this page only */ }
  push();
}

/** Adds the Network tab's rows and sends the saved settings to the server. */
export function initIspSettings(settings: SettingsMenu) {
  const desktop = () => !!nativeStore();
  for (const [route, label] of ROUTES)
    settings.item(label, 'menuitemradio', () => set({ route }), { section: 'network', group: 'Dial-up ISP goes to', checked: () => current.route === route, visible: desktop, keepOpen: true });
  for (const year of YEARS)
    settings.item(String(year), 'menuitemradio', () => set({ year }), { section: 'network', group: 'TheOldNet year', checked: () => current.year === year, visible: () => desktop() && current.route === 'oldnet', keepOpen: true });
  const oldnet = () => desktop() && current.route === 'oldnet';
  const login = 'TheOldNet proxy login';
  settings.field('User name', { section: 'network', group: login, visible: oldnet, value: () => current.oldnetUser, onChange: (v) => set({ oldnetUser: v.trim() }) });
  settings.field('Password', { section: 'network', group: login, visible: oldnet, value: () => current.oldnetPass, onChange: (v) => set({ oldnetPass: v.trim() }) });
  settings.item('Use the published login', 'menuitem', () => set(OLDNET_LOGIN), {
    section: 'network', group: login, keepOpen: true,
    visible: () => oldnet() && (current.oldnetUser !== OLDNET_LOGIN.oldnetUser || current.oldnetPass !== OLDNET_LOGIN.oldnetPass),
  });
  for (const [bps, label] of SPEEDS)
    settings.item(label, 'menuitemradio', () => set({ bps }), { section: 'network', group: 'Modem line speed', checked: () => current.bps === bps, visible: desktop, keepOpen: true });
  push();
}
