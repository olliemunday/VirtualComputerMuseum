// One Macintosh floppy (System 1.0), on the floppy-pack model with the other disks hidden. The pack script as-is: with one disk
// in it, it puts the disk on the table at once as a plain item (its own from then on) and the pack goes.
const FULL = 22;                                           // disks in the model

export function init(host) {
  const ids = host.media.list().map((m) => m.id);          // d1..dN
  const n = ids.length, model = host.node('model');
  for (let i = n + 1; i <= FULL; i++) host.node('d' + i).visible = false;
  // Disk 1 lies on top and the last disk at the bottom (manifest: slot d1 -> node d<n>), so the labels follow.
  ids.forEach((id, k) => { host.node('l' + (n - k)).map = host.media.label(id); });

  let ending = false;
  const inPile = () => ids.filter((id) => host.media.state(id) === 'in');
  const takeTop = () => { const left = inPile(); if (left.length) host.media.take(left[0]); };   // the first slot is the top
  function refresh() {
    host.target(model, { hint: 'Click to take the top disk · Drag to move', tap: true, click: takeTop, drag: model });
    if (!ending && inPile().length <= 1) {     // one disk left (or none): it is a single item now, so the stack goes
      ending = true;
      host.media.spill(() => host.remove({ keep: true }));
    }
  }
  host.media.onChange(refresh);
  refresh();
}
