// Empty 3.5" floppy disk case: 22 places, none with a disk of its own. Open it, hold any floppy and aim at the case: the disk
// goes into the next free place (host.media.accept, see common/box.js acceptDisks). Disks in it come out one by one as in
// windows-nt-31-disk-case.
const DISK_ICON = '<path d="M3 2.5h8.5L13 4v9.5H3z"/><path d="M5.5 2.5V6h5V2.5M5 13.5v-4h6v4"/>';
const DISKS = Array.from({ length: 22 }, (_, i) => i + 1);

export function init(host) {
  const core = createBox(host, {
    title: 'Floppy disks', rim: 0.1, lidOpen: -1.75, flaps: false, acceptDisks: true,
    diskLay: [-Math.PI / 2, 0, 0],
    entries: DISKS.map((i) => ({ role: 'd' + i, slot: 'd' + i, label: 'Disk ' + i, icon: DISK_ICON })),
  });
  core.start();
}
