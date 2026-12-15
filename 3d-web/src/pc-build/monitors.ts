// The monitors a custom PC can stand beside. The chosen one (state.ts monitorId()) sets the Custom PC's monitor
// model and its screen settings: applyMonitor() writes them onto the machine entry in place (main.ts calls it at
// start-up and before remounting on a change), so the machine keeps its identity in MACHINES and the switcher.
//
// The monitors themselves (model, screen mesh, CRT look) are the shared displays in ../tvs.ts; to add one, add it
// there and list its id here.
import type { Machine } from '../machines';
import { findTv, tvFields, TVS } from '../tvs';

export type PcMonitor = {
  id: string;
  name: string;
  /** One line under the name in the setup panel. */
  note: string;
};

// Ids are stored in saved PCs: keep them stable.
const PC_MONITOR_IDS = ['elonex', 'dell-m780', 'lcd-display-1', 'panasonic'];
export const PC_MONITORS: PcMonitor[] = PC_MONITOR_IDS.map((id) => {
  const t = TVS.find((x) => x.id === id)!;
  return { id: t.id, name: t.name, note: t.note };
});
export const DEFAULT_MONITOR = PC_MONITORS[0].id;
export const findMonitor = (id: string | null | undefined): PcMonitor | undefined => PC_MONITORS.find((m) => m.id === id);

/** Put monitor `id`'s model and screen settings on `machine` (in place); '' = no monitor yet (a new PC's draft). */
export function applyMonitor(machine: Machine, id: string) {
  for (const k of ['monitor', 'screenOn', 'screenMesh', 'crt', 'screenOptions', 'tvPower', 'screenLight'] as const) delete machine[k];
  if (!id) return;
  const t = findTv(findMonitor(id)?.id ?? DEFAULT_MONITOR)!;
  Object.assign(machine, tvFields(t.id));
}
