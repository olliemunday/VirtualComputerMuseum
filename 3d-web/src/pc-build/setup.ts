// The custom PC's build panel. For a new PC (the draft behind "Add Custom PC"): a Name field, a card for each monitor
// (monitors.ts) and each case (the catalog's cases; one with no model yet is shown in the Vionex case, assemble.ts),
// the parts form (picker.ts), what is still missing, and Save, enabled once
// it has a name, a monitor and a case and validateBuild() passes. For a saved PC ("Monitor & case…" / "Rename…" in
// the machine menu): the same Name, monitor and case, saved as they change, and Done. Picking a card changes the scene
// at once (state.ts -> main.ts). Same frosted panel as the components picker (picker.ts's .pcb styles, which
// createPartsForm adds to the page).

import { partOptions } from './compat';
import { catalog, findPart } from './types';
import { PC_MONITORS } from './monitors';
import { boardFitsCase, createPartsForm, setPart } from './picker';
import { activePc, currentBuild, draftMissing, isDraftActive, monitorId, nameOf, onBuildChanged, setMonitor, setName } from './state';

const CSS = `
.pcs h3 { margin: 12px 0 6px; font-size: 11.5px; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; color: #6e6e73; }
.pcs-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.pcs .pcs-card { display: flex; flex-direction: column; align-items: flex-start; gap: 3px; min-height: 64px; padding: 10px; border-radius: 12px; text-align: left;
  background: rgba(0,0,0,.05) !important; box-shadow: inset 0 0 0 1.5px transparent; transition: box-shadow .12s, background .12s; }
.pcs .pcs-card:hover { background: rgba(0,0,0,.08) !important; }
.pcs .pcs-card[aria-pressed="true"] { background: rgba(10,132,255,.1) !important; box-shadow: inset 0 0 0 1.5px #0a84ff; }
.pcs-card b { font-weight: 600; line-height: 1.25; }
.pcs-card small { color: #6e6e73; font-size: 11.5px; line-height: 1.3; }
.pcs-card .tag { padding: 1px 6px; border-radius: 6px; background: rgba(0,0,0,.07); color: #6e6e73; font-size: 10.5px; }
.pcs-card .why { color: #d70015; font-size: 11px; line-height: 1.3; }
.pcs .pcb-foot { align-items: center; }
.pcs .pcb-foot button:last-child:not(.plain) { margin-left: auto; }
.pcs-name { width: 100%; box-sizing: border-box; padding: 8px 10px; border-radius: 10px; border: 0; font: inherit; font-size: 14px; color: inherit; background: rgba(0,0,0,.05); }
.pcs-name:focus { outline: 2px solid #0a84ff; outline-offset: 0; }
.pcs-hint { margin: 0 0 8px; padding: 8px 10px; border-radius: 10px; background: rgba(255,159,10,.16); line-height: 1.35; }
.pcs-missing { margin: 10px 0 0; padding: 8px 10px; border-radius: 10px; background: rgba(0,0,0,.04); color: #6e6e73; line-height: 1.4; }
.pcs-missing.ready { color: #248a3d; font-weight: 600; }
.pcs .pcs-fit { margin-top: 2px; padding: 7px 10px; border-radius: 8px; font-weight: 600; background: rgba(0,0,0,.07) !important; }
.pcs .pcb-foot button:disabled, .pcs .pcs-fit:disabled { opacity: .45; cursor: default; }
html[data-theme=dark] .pcs-name, html[data-theme=dark] .pcs-missing, html[data-theme=dark] .pcs .pcs-fit { background: rgba(255,255,255,.08) !important; }
html[data-theme=dark] .pcs-missing { color: #a1a1a6; }
html[data-theme=dark] .pcs h3, html[data-theme=dark] .pcs-card small, html[data-theme=dark] .pcs-card .tag { color: #a1a1a6; }
html[data-theme=dark] .pcs .pcs-card { background: rgba(255,255,255,.08) !important; }
html[data-theme=dark] .pcs .pcs-card[aria-pressed="true"] { background: rgba(10,132,255,.22) !important; }
html[data-theme=dark] .pcs-card .tag { background: rgba(255,255,255,.1); }
html[data-theme=dark] .pcs-card .why { color: #ff6961; }`;

export type PcSetup = {
  /** `focusName` puts the cursor in the Name field; `hint` shows a line at the top (e.g. why it can't be switched on). */
  open(o?: { focusName?: boolean; hint?: string }): void;
  close(): void;
  /** Redraw if shown (the VM started or stopped). */
  refresh(): void;
  readonly isOpen: boolean;
};

/** `onSave` saves the draft (Save pressed, when it is ready); `vmRunning` / `restart` drive "Restart to apply". */
export function initPcSetup(opts: { onSave: () => void; vmRunning: () => boolean; restart: () => void }): PcSetup {
  const parts = createPartsForm({ vmRunning: opts.vmRunning, restart: opts.restart, redraw: () => { if (shown) render(); } });
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const root = document.createElement('aside');
  root.className = 'pcb pcs';
  root.setAttribute('aria-label', 'Build your PC');
  document.body.appendChild(root);
  root.addEventListener('pointerdown', (e) => e.stopPropagation());
  root.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); e.stopPropagation(); });
  let shown = false;
  let hint = '';

  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', text = '') => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  };
  const card = (name: string, note: string, selected: boolean, onPick: () => void, extra: HTMLElement[] = []) => {
    const b = el('button', 'pcs-card');
    b.setAttribute('aria-pressed', String(selected));
    b.append(el('b', '', name));
    if (note) b.append(el('small', '', note));
    b.append(...extra);
    b.addEventListener('click', onPick);
    return b;
  };

  // The draft's "still needed" line and Save button, updated as the name is typed (without redrawing the panel).
  let missingEl: HTMLElement | null = null, saveBtn: HTMLButtonElement | null = null;
  function updateSave() {
    if (!missingEl || !saveBtn) return;
    const missing = draftMissing();
    missingEl.className = missing.length ? 'pcs-missing' : 'pcs-missing ready';
    missingEl.textContent = missing.length ? `Still needed: ${missing.join('; ')}.` : 'Ready to save.';
    saveBtn.disabled = missing.length > 0;
    saveBtn.title = missing.length ? `Still needed: ${missing.join('; ')}` : '';
  }

  function render() {
    const build = currentBuild();
    const draft = isDraftActive();
    root.replaceChildren();
    missingEl = saveBtn = null;
    const head = el('div', 'pcb-head');
    const x = el('button', 'pcb-x', '×');
    x.setAttribute('aria-label', 'Close');
    x.addEventListener('click', close);
    head.append(el('h2', '', draft ? 'New Custom PC' : 'Custom PC'), x);
    root.append(head);

    const body = el('div', 'pcb-body');
    if (hint) body.appendChild(el('p', 'pcs-hint', hint));
    if (draft) body.appendChild(el('p', 'pcb-note', 'Name your PC, choose a monitor, a case and the parts. Save it to keep it in the list.'));
    body.appendChild(el('h3', '', 'Name'));
    const name = el('input', 'pcs-name');
    name.type = 'text';
    name.maxLength = 40;
    name.placeholder = 'e.g. My Pentium II';
    name.setAttribute('aria-label', 'Name');
    name.value = nameOf(activePc());
    const key = activePc();
    if (draft) name.addEventListener('input', () => { setName(key, name.value); updateSave(); });
    else name.addEventListener('change', () => { setName(key, name.value); name.value = nameOf(key); });
    name.addEventListener('keydown', (e) => { if (e.key === 'Enter') name.blur(); });
    body.appendChild(name);

    body.appendChild(el('h3', '', 'Monitor'));
    const mons = el('div', 'pcs-grid');
    for (const m of PC_MONITORS) mons.appendChild(card(m.name, m.note, m.id === monitorId(), () => setMonitor(m.id)));
    body.appendChild(mons);

    body.appendChild(el('h3', '', 'Case'));
    const cases = el('div', 'pcs-grid');
    for (const o of partOptions(build, 'case', 0)) {
      const extra: HTMLElement[] = [];
      if (!o.part.model) extra.push(el('span', 'tag', 'No model yet'));
      // Picking a case the board doesn't fit swaps in a board that does (picker.ts setPart); say so, not "clash".
      if (!boardFitsCase(build.board, o.part.id)) {
        const board = catalog.board.find((p) => boardFitsCase(p.id, o.part.id));
        extra.push(el('span', 'why', board ? `Takes ${findPart('case', o.part.id)!.formFactors.join('/')} boards: picking it swaps in the ${board.name}` : 'No board in the catalog fits it yet'));
      } else if (!o.ok) extra.push(el('span', 'why', o.reasons[0]));
      cases.appendChild(card(o.part.name, findPart('case', o.part.id)?.formFactors.join(', ') ?? '', o.part.id === build.case, () => setPart('case', o.part.id), extra));
    }
    body.appendChild(cases);

    body.append(...parts.render());
    if (draft) {
      missingEl = el('p', 'pcs-missing');
      body.appendChild(missingEl);
    }
    root.appendChild(body);

    const foot = el('div', 'pcb-foot');
    foot.appendChild(parts.floppyButton());
    if (draft) {
      saveBtn = el('button', '', 'Save PC');
      saveBtn.addEventListener('click', () => { if (!draftMissing().length) opts.onSave(); });
      foot.appendChild(saveBtn);
      updateSave();
    } else {
      const done = el('button', '', 'Done');
      done.addEventListener('click', close);
      foot.appendChild(done);
    }
    root.appendChild(foot);
  }

  function open(o: { focusName?: boolean; hint?: string } = {}) {
    hint = o.hint ?? '';
    render();
    shown = true;
    root.setAttribute('data-show', '');
    if (o.focusName) setTimeout(() => { const n = root.querySelector<HTMLInputElement>('.pcs-name'); n?.focus(); n?.select(); }, 50);
  }
  function close() { shown = false; hint = ''; root.removeAttribute('data-show'); }
  onBuildChanged(() => { if (shown) render(); });
  return { open, close, refresh: () => { if (shown) render(); }, get isOpen() { return shown; } };
}
