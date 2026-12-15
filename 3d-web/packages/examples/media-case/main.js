// A media slot: the "disk" slot is bound to a library image (Packages panel). While it is out of the case (in the hand, on
// the table or in a drive) the app hides the "disk" node. host.media.label draws the image's name on a node.
export function init(host) {
  const lid = host.node('lid');
  const disk = host.node('disk');
  const label = host.node('label');
  const box = host.node('model');
  let open = false, busy = false;

  label.map = host.media.label('disk');      // the slot's item name, drawn like a floppy label

  function refresh() {
    host.target(lid, { hint: open ? 'Click to close the case' : 'Click to open the case', highlight: lid, click: toggle });
    if (open && host.media.state('disk') !== 'out')
      host.target(disk, { hint: 'Click to take the disk', highlight: disk, click: () => host.media.take('disk') });
    host.target(box, { hint: 'Drag to move', drag: box });
  }
  async function toggle() {
    if (busy) return;
    busy = true; open = !open; refresh();
    await lid.tween({ rotation: [open ? -1.9 : 0, 0, 0] }, 500, 'easeOut');
    busy = false;
  }
  host.media.onChange(refresh);
  refresh();
}
