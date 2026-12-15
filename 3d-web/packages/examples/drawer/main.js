// A drawer: tween a node's position, change a material colour, show a notice, add a menu action.
export function init(host) {
  const drawer = host.node('drawer');
  const front = host.node('front');
  const box = host.node('model');
  const closed = drawer.position;            // [x, y, z] as modelled
  let open = false, busy = false;

  async function toggle() {
    if (busy) return;
    busy = true;
    open = !open;
    front.emissive = open ? '#3a2a00' : '#000000';
    await drawer.tween({ position: [closed[0], closed[1], closed[2] + (open ? 0.12 : 0)] }, 450, 'easeInOut');
    busy = false;
    if (open) host.notice('The drawer is empty.');
    host.actions(open ? [{ label: 'Close drawer', onClick: toggle }] : []);
  }

  host.target(front, { hint: 'Click to open or close the drawer', highlight: front, click: toggle });
  host.target(box, { hint: 'Drag to move', drag: box });
}
