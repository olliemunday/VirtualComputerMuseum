// The custom PC's parts picker: a frosted panel (on the right; a bottom sheet on narrow screens) with a Stock /
// Custom toggle, one row per slot (Case, Board, CPU, RAM 1..N, Video, Sound, Hard disk, CD-ROM, Floppy A/B) whose
// dropdown lists the catalog with incompatible parts greyed and the reason given, a spec summary with the build's
// problems, and the "Floppy images…" manager. It is opened from the machine menu (a SwitcherAction in main.ts).
//
// setPart(slot, partId) is the one way parts change (drag-into-slot will call it too). Every change is saved
// (state.ts), which re-assembles the 3D tower and, while the VM runs, offers "Restart to apply".

import { type Build, type PartKind, findPart } from './types';
import { partOptions, validateBuild } from './compat';
import { memSizeKB } from './config';
import { buildMode, currentBuild, diskInDrive, needsRestart, onBuildChanged, onDiskChanged, setBuild, setDiskInDrive, setMode } from './state';
import { type FloppyImage, listFloppyImages, onFloppyImagesChanged, openFloppyImageManager } from './floppy-images';

/** A slot: a part kind, or a RAM slot / floppy drive by index ('ram0', 'fdd1'). */
export type Slot = 'case' | 'board' | 'cpu' | 'gpu' | 'sound' | 'hdd' | 'cdrom' | `ram${number}` | `fdd${number}`;

const slotKind = (slot: Slot): { kind: PartKind; index: number } => {
  const m = /^(ram|fdd)(\d+)$/.exec(slot);
  return m ? { kind: m[1] as PartKind, index: +m[2] } : { kind: slot as PartKind, index: 0 };
};

/** Put `partId` (null = empty) in `slot` of the custom build. A board change resizes the RAM slots to fit it. */
export function setPart(slot: Slot, partId: string | null) {
  const b = currentBuild();
  const { kind, index } = slotKind(slot);
  if (kind === 'ram') { while (b.ram.length <= index) b.ram.push(null); b.ram[index] = partId; }
  else if (kind === 'fdd') b.fdd[index] = partId;
  else if (kind === 'case' || kind === 'board' || kind === 'cpu') { if (!partId) return; (b as unknown as Record<string, string>)[kind] = partId; }
  else (b as unknown as Record<string, string | null>)[kind] = partId;
  if (kind === 'board') {
    const n = findPart('board', partId)?.ram.slots ?? b.ram.length;
    b.ram = Array.from({ length: n }, (_, i) => b.ram[i] ?? null);
  }
  setBuild(b);
}

const CSS = `
.pcb { position: fixed; z-index: 7; top: 64px; right: 16px; bottom: 96px; width: 360px; display: flex; flex-direction: column;
  font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; border-radius: 20px; overflow: hidden;
  background: rgba(255,255,255,.82); backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.18); opacity: 0; transform: translateX(16px);
  transition: opacity .18s, transform .25s cubic-bezier(.3,.7,.2,1); pointer-events: none; }
.pcb[data-show] { opacity: 1; transform: none; pointer-events: auto; }
.pcb button, .pcb select { font: inherit; color: inherit; }
.pcb button { border: 0; cursor: pointer; background: none; }
.pcb button:focus-visible, .pcb select:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.pcb-head { display: flex; align-items: center; gap: 8px; padding: 14px 14px 8px; }
.pcb-head h2 { flex: 1; margin: 0; font-size: 15px; font-weight: 600; letter-spacing: -.01em; }
.pcb-x { width: 28px; height: 28px; border-radius: 50%; background: rgba(0,0,0,.06) !important; font-size: 15px; line-height: 1; }
.pcb-seg { display: flex; margin: 0 14px 8px; padding: 2px; border-radius: 10px; background: rgba(0,0,0,.06); }
.pcb-seg button { flex: 1; padding: 6px 0; border-radius: 8px; font-weight: 600; color: #6e6e73; }
.pcb-seg button[aria-pressed="true"] { background: #fff; color: #1d1d1f; box-shadow: 0 1px 3px rgba(0,0,0,.12); }
.pcb-restart { display: flex; align-items: center; gap: 8px; margin: 0 14px 8px; padding: 8px 10px; border-radius: 11px; background: rgba(255,159,10,.16); }
.pcb-restart span { flex: 1; }
.pcb-restart button, .pcb-foot button { padding: 6px 10px; border-radius: 8px; font-weight: 600; background: #0a84ff !important; color: #fff; }
.pcb-body { flex: 1; overflow-y: auto; padding: 0 14px 10px; }
.pcb-note { margin: 2px 0 10px; color: #6e6e73; line-height: 1.35; }
.pcb-row { display: grid; grid-template-columns: 78px 1fr; align-items: center; gap: 4px 8px; padding: 5px 0; border-top: .5px solid rgba(0,0,0,.08); }
.pcb-row label { font-weight: 600; font-size: 12px; color: #3a3a3f; }
.pcb-row select { width: 100%; min-width: 0; padding: 5px 6px; border-radius: 8px; border: 0; background: rgba(0,0,0,.05); }
.pcb-row select:disabled { opacity: .55; }
.pcb-row select.disk { grid-column: 2; }
.pcb-row .why { grid-column: 2; color: #d70015; font-size: 11.5px; line-height: 1.3; }
.pcb-row .tag { grid-column: 2; color: #8e8e93; font-size: 11px; }
.pcb-spec { margin-top: 10px; padding: 10px; border-radius: 12px; background: rgba(0,0,0,.04); line-height: 1.5; }
.pcb-spec b { font-weight: 600; }
.pcb-spec ul { margin: 6px 0 0; padding-left: 18px; }
.pcb-spec .bad { color: #d70015; }
.pcb-spec .ok { color: #248a3d; font-weight: 600; }
.pcb-spec .info { color: #6e6e73; }
.pcb-foot { display: flex; gap: 8px; padding: 10px 14px 14px; border-top: .5px solid rgba(0,0,0,.08); }
.pcb-foot button.plain { background: rgba(0,0,0,.07) !important; color: inherit; }
html[data-theme=dark] .pcb { color: #f5f5f7; background: rgba(40,40,44,.84); }
html[data-theme=dark] .pcb-x, html[data-theme=dark] .pcb-seg, html[data-theme=dark] .pcb-row select, html[data-theme=dark] .pcb-spec { background: rgba(255,255,255,.08) !important; }
html[data-theme=dark] .pcb-seg button[aria-pressed="true"] { background: rgba(255,255,255,.2); color: #fff; }
html[data-theme=dark] .pcb-row label { color: #d1d1d6; }
html[data-theme=dark] .pcb-row, html[data-theme=dark] .pcb-foot { border-color: rgba(255,255,255,.1); }
html[data-theme=dark] .pcb-note, html[data-theme=dark] .pcb-spec .info, html[data-theme=dark] .pcb-seg button { color: #a1a1a6; }
html[data-theme=dark] .pcb-row .why, html[data-theme=dark] .pcb-spec .bad { color: #ff6961; }
html[data-theme=dark] .pcb-foot button.plain { background: rgba(255,255,255,.1) !important; }
@media (max-width: 640px) {
  .pcb { top: auto; left: 0; right: 0; bottom: 0; width: auto; max-height: 72vh; border-radius: 20px 20px 0 0; transform: translateY(24px);
    padding-bottom: calc(76px + env(safe-area-inset-bottom)); }   /* clear of the switcher capsule */
}
@media (prefers-reduced-motion: reduce) { .pcb { transition: none; } }`;

const LABELS: Record<string, string> = { case: 'Case', board: 'Board', cpu: 'CPU', gpu: 'Video', sound: 'Sound', hdd: 'Hard disk', cdrom: 'CD-ROM' };
const NULLABLE = new Set<PartKind>(['ram', 'gpu', 'sound', 'hdd', 'cdrom', 'fdd']);

const mb = (kb: number) => kb >= 1024 ? `${+(kb / 1024).toFixed(1)} MB` : `${kb} KB`;

export type PcPicker = { open(): void; close(): void; toggle(): void; /** Redraw (the VM started or stopped). */ refresh(): void; readonly isOpen: boolean };

/**
 * `vmRunning()` says whether the tower's VM is on (for "Restart to apply"); `restart()` turns it off and on again
 * with the new build.
 */
export function initPcPicker(opts: { vmRunning: () => boolean; restart: () => void }): PcPicker {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const root = document.createElement('aside');
  root.className = 'pcb';
  root.setAttribute('aria-label', 'Custom PC parts');
  document.body.appendChild(root);
  // Clicks and keys in the panel stay out of the scene.
  root.addEventListener('pointerdown', (e) => e.stopPropagation());
  root.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); e.stopPropagation(); });
  let shown = false;
  let images: Omit<FloppyImage, 'data'>[] = [];
  const loadImages = () => void listFloppyImages().then((l) => { images = l.map(({ id, name }) => ({ id, name })); if (shown) render(); });
  loadImages();
  onFloppyImagesChanged(loadImages);
  onDiskChanged(() => { if (shown) render(); });

  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', text = '') => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  };

  function row(build: Build, slot: Slot, label: string, custom: boolean): HTMLElement {
    const { kind, index } = slotKind(slot);
    const r = el('div', 'pcb-row');
    const id = `pcb-${slot}`;
    const l = el('label', '', label);
    l.htmlFor = id;
    const sel = el('select');
    sel.id = id;
    sel.disabled = !custom;
    const value = kind === 'ram' ? build.ram[index] ?? null : kind === 'fdd' ? build.fdd[index] : (build as unknown as Record<string, string | null>)[kind];
    if (NULLABLE.has(kind)) sel.appendChild(new Option('None', ''));
    let current: ReturnType<typeof partOptions>[number] | undefined;
    for (const o of partOptions(build, kind, index)) {
      const tag = o.part.model ? '' : ' · no model yet';
      const text = o.ok ? `${o.part.name}${tag}` : `${o.part.name}${tag} — ${o.reasons[0]}`;
      const opt = new Option(text.length > 90 ? text.slice(0, 89) + '…' : text, o.part.id);
      opt.title = o.reasons.join('; ');
      // Case, board and CPU stay pickable when they clash (marked ⚠, the problem listed below), or a build could
      // never move from one board family to another; other parts that don't fit can't be picked.
      const structural = kind === 'case' || kind === 'board' || kind === 'cpu';
      if (!o.ok && structural) opt.text = `⚠ ${opt.text}`;
      opt.disabled = !o.ok && !structural && o.part.id !== value;
      sel.appendChild(opt);
      if (o.part.id === value) current = o;
    }
    sel.value = value ?? '';
    sel.addEventListener('change', () => setPart(slot, sel.value || null));
    r.append(l, sel);
    // A floppy drive: which kept image is in it (swapped live while the PC runs).
    if (kind === 'fdd' && value && custom) {
      const disk = el('select');
      disk.className = 'disk';
      disk.setAttribute('aria-label', `Disk in ${label}`);
      disk.appendChild(new Option('No disk', ''));
      for (const img of images) disk.appendChild(new Option(`Disk: ${img.name}`, img.id));
      disk.value = images.some((i) => i.id === diskInDrive(index)) ? diskInDrive(index)! : '';
      disk.addEventListener('change', () => setDiskInDrive(index, disk.value || null));
      r.appendChild(disk);
    }
    if (current && !current.ok) r.appendChild(el('div', 'why', current.reasons.join('; ')));
    else if (current && !current.part.model) r.appendChild(el('div', 'tag', 'No 3D model yet'));
    return r;
  }

  function render() {
    const build = currentBuild(), mode = buildMode(), custom = mode === 'custom';
    root.replaceChildren();
    const head = el('div', 'pcb-head');
    const x = el('button', 'pcb-x', '×');
    x.setAttribute('aria-label', 'Close');
    x.addEventListener('click', close);
    head.append(el('h2', '', 'Build your PC'), x);
    const seg = el('div', 'pcb-seg');
    seg.setAttribute('role', 'group');
    for (const m of ['stock', 'custom'] as const) {
      const b = el('button', '', m === 'stock' ? 'Stock' : 'Custom');
      b.setAttribute('aria-pressed', String(m === mode));
      b.addEventListener('click', () => setMode(m));
      seg.appendChild(b);
    }
    root.append(head, seg);
    if (opts.vmRunning() && needsRestart()) {
      const bar = el('div', 'pcb-restart');
      const go = el('button', '', 'Restart');
      go.addEventListener('click', () => opts.restart());
      bar.append(el('span', '', 'The PC is running the old parts. Restart to apply.'), go);
      root.appendChild(bar);
    }
    const body = el('div', 'pcb-body');
    body.appendChild(el('p', 'pcb-note', custom
      ? 'Pick a part for each slot. Parts that don\'t fit this build are greyed out with the reason.'
      : 'Stock runs the Vionex as it shipped (Windows 95 on a 486DX4-100). Switch to Custom to choose your own parts.'));
    const board = findPart('board', build.board);
    const slots: [Slot, string][] = [['case', 'Case'], ['board', 'Board'], ['cpu', 'CPU']];
    for (let i = 0; i < (board?.ram.slots ?? build.ram.length); i++) slots.push([`ram${i}`, `RAM ${i + 1}`]);
    slots.push(['gpu', LABELS.gpu], ['sound', LABELS.sound], ['hdd', LABELS.hdd], ['cdrom', LABELS.cdrom], ['fdd0', 'Floppy A:'], ['fdd1', 'Floppy B:']);
    for (const [slot, label] of slots) body.appendChild(row(build, slot, label, custom));

    // Spec summary and problems.
    const v = validateBuild(build);
    const cpu = findPart('cpu', build.cpu), gpu = findPart('gpu', build.gpu), hdd = findPart('hdd', build.hdd);
    const spec = el('div', 'pcb-spec');
    const line = (k: string, val: string) => { const p = el('div'); p.append(el('b', '', `${k}: `), document.createTextNode(val)); spec.appendChild(p); };
    line('CPU', cpu?.name ?? 'none');
    line('Memory', mb(memSizeKB(build)));
    line('Video', gpu?.name ?? 'none');
    line('Disk', hdd ? `${hdd.name} (${Math.round(hdd.cylinders * hdd.heads * hdd.sectors * 512 / 1048576)} MB)` : 'none');
    const ul = el('ul');
    if (v.ok) spec.appendChild(el('div', 'ok', 'Ready to boot'));
    for (const r of v.reasons) ul.appendChild(el('li', 'bad', r));
    for (const n of v.notes) ul.appendChild(el('li', 'info', n));
    if (ul.childElementCount) spec.appendChild(ul);
    body.appendChild(spec);
    root.appendChild(body);

    const foot = el('div', 'pcb-foot');
    const fl = el('button', 'plain', 'Floppy images…');
    fl.addEventListener('click', () => void openFloppyImageManager());
    foot.appendChild(fl);
    root.appendChild(foot);
  }

  function open() { render(); shown = true; root.setAttribute('data-show', ''); }
  function close() { shown = false; root.removeAttribute('data-show'); }
  onBuildChanged(() => { if (shown) render(); });
  return { open, close, toggle: () => (shown ? close() : open()), refresh: () => { if (shown) render(); }, get isOpen() { return shown; } };
}
