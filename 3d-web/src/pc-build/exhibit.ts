// The exhibit for a saved custom PC: the generic custom-PC exhibit (exhibits.ts 'custom-pc') with this PC's own
// parts as its spec table.

import type { Exhibit } from '../exhibits';
import type { SavedPc } from './state';
import { findPart } from './types';
import { memSizeKB } from './config';
import { findMonitor } from './monitors';

export function savedPcExhibit(base: Exhibit, pc: SavedPc): Exhibit {
  const b = pc.build;
  const name = (kind: Parameters<typeof findPart>[0], id: string | null) => findPart(kind, id)?.name ?? 'none';
  const kb = memSizeKB(b);
  const mem = kb >= 1024 ? `${Math.round(kb / 1024)} MB` : `${kb} KB`;
  const hdd = findPart('hdd', b.hdd);
  const disk = hdd ? `${hdd.name} (${Math.round(hdd.cylinders * hdd.heads * hdd.sectors * 512 / 1048576)} MB)` : 'none';
  const drives = [name('cdrom', b.cdrom), ...b.fdd.map((id) => name('fdd', id))].filter((n) => n !== 'none').join(', ') || 'none';
  return {
    ...base,
    maker: 'You (from standard parts)',
    released: new Date(pc.savedAt).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }),
    tagline: 'A PC you built, part by part.',
    specs: [
      ['Case', name('case', b.case)],
      ['Board', name('board', b.board)],
      ['Processor', name('cpu', b.cpu)],
      ['Memory', mem],
      ['Video', name('gpu', b.gpu)],
      ['Sound', name('sound', b.sound)],
      ['Modem', name('modem', b.modem ?? null)],
      ['Hard disk', disk],
      ['Drives', drives],
      ['Monitor', findMonitor(pc.monitor)?.name ?? 'none'],
      ['This exhibit runs', '86Box, set up from these parts'],
    ],
  };
}
