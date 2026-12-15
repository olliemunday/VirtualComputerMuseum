// A generic retail software box. The model is the same for every title: the carton walls, the lid, the guide book, the
// CD sleeve and the CD label are blank white nodes, and the package's own images ("assets") are put on them as textures.
// Lid, flaps, guide and sleeve are the shared carton code (common/box.js, put in front of this file by the build); this adds
// the CD sleeve: with the sleeve on the table a click slides the CD out of its open end, and taking it puts the CD-ROM
// slot's disc in the hand. "Pack away" slides the CD back, returns everything and closes the lid.
// The disc image is downloaded by the desktop app the first time it is used (manifest media[].url).
const TITLE = 'Software Box';
const CD_SLIDE = 0.127;                       // m the CD slides out of the sleeve along its +y
const CD_ICON = '<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="1.5"/>';
export function init(host) {
  // One image per print node: the node's role in the manifest "nodes" is also the "assets" key.
  for (const name of ['front', 'back', 'left', 'right', 'top', 'bottom', 'book_front', 'book_back', 'book_spine', 'sleeve_front', 'sleeve_back', 'disc'])
    host.node(name).map = host.texture(name);
  const core = createBox(host, {
    title: TITLE, rim: 0.25265, lidOpen: -2.0, flapOpen: Math.PI / 2,
    entries: [
      { role: 'book', label: 'Guide', icon: '<path d="M3.5 2.5h8a1.5 1.5 0 0 1 1.5 1.5v9.5H5A1.5 1.5 0 0 1 3.5 12z"/><path d="M3.5 12A1.5 1.5 0 0 1 5 10.5h8"/>' },
      { role: 'sleeve', label: 'CD-ROM', icon: '<rect x="2.5" y="2.5" width="11" height="11" rx="1"/><circle cx="8" cy="8" r="3.5"/><circle cx="8" cy="8" r="0.8"/>' },
    ],
    moving: ['cd'],
  });
  const { N, R, s, where, refresh } = core;
  const sleeve = N('sleeve'), cd = N('cd'), cdRest = R('cd');
  let cdSlid = false;
  const sleeveOut = () => where.sleeve === 'out';
  const takeCD = () => { if (!s.busy) { host.chooser(null); host.media.take('cd'); } };
  async function slideCD(out) {
    if (s.busy) return;
    s.busy = true; cdSlid = out; host.chooser(null); refresh();
    const p = cdRest.pos.slice();
    if (out) p[1] += CD_SLIDE;
    await cd.tween({ position: p }, 500, 'easeOut');
    s.busy = false; refresh();
    if (cdSlid && sleeveOut() && core.slotIn('cd')) host.chooser({
      title: 'In the CD sleeve', anchor: sleeve,
      rows: [{ id: 'cd', label: 'CD-ROM', icon: CD_ICON, node: cd }],
      onPick: takeCD,
      actions: [{ label: 'Slide the CD back in', onClick: () => slideCD(false) }],
    });
  }
  core.extraTargets = (t) => {
    if (!sleeveOut() || !core.slotIn('cd')) return;
    t.sleeve = {
      hint: (cdSlid ? 'Click to slide the CD back in' : 'Click to slide out the CD') + ' · drag to move',
      click: () => slideCD(!cdSlid), drag: sleeve, highlight: sleeve,
    };
    if (cdSlid) t.cd = { hint: 'Click to take out the CD', click: takeCD, highlight: cd };
  };
  core.isFree = (role) => role !== 'sleeve' || core.slotIn('cd');
  core.onMedia = () => {
    if (host.media.state('cd') === 'out' && cdSlid) { cd.position = cdRest.pos; cdSlid = false; host.chooser(null); }
  };
  core.touched = () => cdSlid;
  core.saveExtra = () => ({ cdSlid });
  core.restoreExtra = (x) => {
    if (!x.cdSlid || !sleeveOut() || !core.slotIn('cd')) return;
    const p = cdRest.pos.slice(); p[1] += CD_SLIDE;
    cd.position = p; cdSlid = true;
  };
  core.beforePack = async () => {
    if (!cdSlid) return;
    await cd.tween({ position: cdRest.pos }, 400, 'easeOut');
    cdSlid = false;
  };
  core.start();
}
