// The smallest useful package: click the lid to swing it open or shut. `model` (the whole GLB) is always available as a node.
export function init(host) {
  const lid = host.node('lid');
  const box = host.node('model');
  let open = false, busy = false;

  host.target(lid, {
    hint: 'Click to open or close the lid',
    highlight: lid,
    click: async () => {
      if (busy) return;
      busy = true;
      open = !open;
      await lid.tween({ rotation: [open ? -1.9 : 0, 0, 0] }, 500, 'easeOut');
      busy = false;
    },
  });
  // Anywhere else on the box: drag to move it.
  host.target(box, { hint: 'Drag to move', drag: box });
}
