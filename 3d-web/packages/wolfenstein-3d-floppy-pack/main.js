// Floppy pack: the disks lie flat in a stack (the media slots d1..dN; the model holds 22 and the rest are hidden). A click
// takes the top disk (its own item from then on), a drag moves the stack. When one disk is left it just becomes a normal
// item where it lies and the stack is gone. Reused for any disk pack by listing its slots in the manifest.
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
