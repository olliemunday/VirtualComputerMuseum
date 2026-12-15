// The saved custom PCs as machines: each is its own entry in MACHINES (after "Add Custom PC", the 'custom-pc'
// template in machines.ts), id 'custom-pc-<buildId>', named by the user, with a short spec as its `os` line.
// syncPcMachines() brings MACHINES in line with state.ts's list in place, keeping each existing entry's object
// (stages and the switcher hold them), so call it at start-up, before machineFromUrl(), and after any change.

import { MACHINES, type Machine } from '../machines';
import { ADD_PC_ID, listPcs, machineIdFor, pcKeyFor, specLine } from './state';

const byId = new Map<string, Machine>();

export const addPcMachine = (): Machine => MACHINES.find((m) => m.id === ADD_PC_ID)!;
export const isSavedPcMachine = (m: Machine) => !!m.build && m.id !== ADD_PC_ID && pcKeyFor(m.id) !== null;

/** Bring MACHINES' saved-PC entries in line with the saved list. Returns true if entries were added or removed. */
export function syncPcMachines(): boolean {
  if (import.meta.env.WEB_RELEASE) return false;   // no Custom PC Builder on the website (machines.ts)
  const template = addPcMachine();
  const pcs = listPcs();
  const want = new Set(pcs.map((p) => machineIdFor(p.id)));
  let changed = false;
  // Drop the deleted ones.
  for (let i = MACHINES.length - 1; i >= 0; i--) {
    const m = MACHINES[i];
    if (isSavedPcMachine(m) && !want.has(m.id)) { MACHINES.splice(i, 1); byId.delete(m.id); changed = true; }
  }
  // Add new ones after the template (and the saved PCs already there), and refresh names and specs.
  for (const pc of pcs) {
    const id = machineIdFor(pc.id);
    let m = byId.get(id);
    if (!m) {
      m = { ...template, id, monitor: template.monitor && { ...template.monitor }, cover: template.cover && { ...template.cover } };
      byId.set(id, m);
      let at = MACHINES.indexOf(template) + 1;
      while (at < MACHINES.length && isSavedPcMachine(MACHINES[at])) at++;
      MACHINES.splice(at, 0, m);
      changed = true;
    }
    m.name = pc.name;
    m.os = specLine(pc.build);
  }
  return changed;
}
