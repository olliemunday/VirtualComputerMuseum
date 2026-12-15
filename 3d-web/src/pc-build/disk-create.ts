// "New disk image…" for the custom PC builder (desktop app only): makes a blank, sparse hard disk image in the app's
// media folder, adds it to the media library (kind hdd), and offers it as the hard disk in the picker. The size is
// checked against the board's BIOS limits (hddBios): 504 MB without LBA, 8.4 GB without INT13 extensions.
import { pickerEl, pickerOverlay } from '../bios-picker';
import { createHddImage, geometryForMb, hddBytes } from '../media/library';
import { nativeStore } from '../vm/native';
import { type Build, catalog, findPart } from './types';
import { checkPart } from './compat';
import { currentBuild, setBuild } from './state';

const SIZES_MB = [50, 100, 250, 500, 1000, 2000, 4000, 8000];

/** Largest size (MB) the build's board BIOS can address, with the reason, or null when unlimited here. */
export function biosLimitMb(build: Build): { mb: number; why: string } | null {
  const bios = findPart('board', build.board)?.hddBios;
  if (!bios) return null;
  if (!bios.lba) return { mb: 504, why: 'this board\'s BIOS has no LBA (504 MB limit)' };
  if (!bios.int13ext) return { mb: 8064, why: 'this board\'s BIOS has no INT13 extensions (8.4 GB limit)' };
  return null;
}

/** Makes `id` the PC's hard disk image; with no hard drive fitted yet, fits the first one the build accepts. */
export function assignDiskImage(id: string | null) {
  const b = currentBuild();
  if (id && !b.hdd) b.hdd = catalog.hdd.find((p) => checkPart(b, 'hdd', p.id).ok)?.id ?? null;
  b.hddImage = id;
  setBuild(b);
}

export const diskImagesAvailable = () => !!nativeStore();

/** Lists the library's app-made hard disks; picking one makes it this PC's hard disk. Resolves when closed. */
export function openPickDiskDialog(images: { id: string; name: string }[]): Promise<void> {
  return new Promise((resolve) => {
    const o = pickerOverlay(() => close());
    const close = () => { o.close(); resolve(); };
    const { card } = o;
    card.append(pickerEl('h2', '', 'Disks in the library'));
    if (!images.length) card.append(pickerEl('p', '', 'No hard disk images yet. Create one first.'));
    for (const img of images) {
      const b = pickerEl('button', 'bp-link', img.name) as HTMLButtonElement;
      b.addEventListener('click', () => { assignDiskImage(img.id); close(); });
      card.append(b);
    }
    const row = pickerEl('div', 'bp-row');
    const cancel = pickerEl('button', '', 'Cancel') as HTMLButtonElement;
    cancel.addEventListener('click', close);
    row.append(cancel);
    card.append(row);
  });
}

/** Asks for a name and size, creates the image, and (if `use`) makes it this PC's hard disk. Resolves when closed. */
export function openNewDiskDialog(use = true): Promise<void> {
  return new Promise((resolve) => {
    const o = pickerOverlay(() => close());
    const close = () => { o.close(); resolve(); };
    const build = currentBuild();
    const limit = biosLimitMb(build);
    const part = findPart('hdd', build.hdd);
    const partMb = part ? Math.floor(hddBytes(part) / 1048576) : 0;
    const { card } = o;
    card.append(pickerEl('h2', '', 'New disk image'),
      pickerEl('p', '', 'A blank hard disk kept as a file in the app folder. It appears in the Library and can be this PC\'s hard disk. Installing an OS onto it is up to you.'));

    const name = Object.assign(document.createElement('input'), { type: 'text', value: 'New disk', maxLength: 60, ariaLabel: 'Disk name' });
    const size = document.createElement('select');
    size.setAttribute('aria-label', 'Disk size');
    for (const mb of SIZES_MB) size.appendChild(new Option(mb >= 1000 ? `${mb / 1000} GB` : `${mb} MB`, String(mb)));
    if (partMb && !SIZES_MB.includes(partMb)) size.appendChild(new Option(`${partMb} MB (matches ${part!.name})`, String(partMb)));
    size.value = String(partMb && SIZES_MB.includes(partMb) ? partMb : Math.min(500, limit?.mb ?? 500));
    const note = pickerEl('p', 'bp-err');
    const refresh = () => {
      const mb = +size.value;
      note.textContent = limit && mb > limit.mb ? `Too big: ${limit.why}.` : '';
      create.disabled = !!note.textContent;
    };
    const row = pickerEl('div', 'bp-row');
    const cancel = pickerEl('button', '', 'Cancel') as HTMLButtonElement;
    const create = pickerEl('button', 'yes', 'Create') as HTMLButtonElement;
    row.append(cancel, create);
    const label = (text: string, input: HTMLElement) => { const l = pickerEl('label', '', text); l.appendChild(input); return l; };
    card.append(label('Name ', name), label('Size ', size), note, row);
    size.addEventListener('change', refresh);
    refresh();
    cancel.addEventListener('click', close);
    create.addEventListener('click', () => {
      create.disabled = true;
      note.textContent = 'Creating…';
      void createHddImage(name.value, geometryForMb(+size.value)).then((item) => {
        if (use) assignDiskImage(item.id);
        close();
      }, (e) => { note.textContent = e instanceof Error ? e.message : String(e); create.disabled = false; });
    });
    name.focus();
    name.select();
  });
}
