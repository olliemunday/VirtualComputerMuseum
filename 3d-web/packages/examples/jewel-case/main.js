// A generic CD jewel case. The model is the same for every title: the front cover, the inside of the cover, the back
// liner and the CD label are blank white nodes, and the package's own images ("assets": front, inside, back, disc) are
// put on them as textures. The case lies flat; the lid hinges about the case's local Y axis (the hinge edge). The CD is a
// media slot: open the case, click the CD to take it. While it is out of the case the app hides the "cd" node.
const LID_OPEN = -2.67;     // rad about local Y (about 153 degrees)

export function init(host) {
  const lid = host.node('lid');
  const cd = host.node('cd');
  const box = host.node('model');
  let open = false, busy = false;

  host.node('cover').map = host.texture('front');
  host.node('inside').map = host.texture('inside');
  host.node('liner').map = host.texture('back');
  host.node('label').map = host.texture('disc');

  function refresh() {
    // The case is picked up with a click like every object (drag: box); the right-click menu opens and closes it.
    const hint = open ? 'Click to close the case' : 'Click to open the case';
    host.target(lid, { hint, highlight: lid, click: toggle, drag: box });
    host.media.seal(!open);   // a held CD goes back only into an open case
    if (open && host.media.state('cd') === 'in')
      host.target(cd, { hint: 'Click to take the CD', highlight: cd, click: () => host.media.take('cd') });
    host.target(box, { hint, highlight: box, click: toggle, drag: box });   // the whole case, not only the lid (the CD has its own target)
  }
  async function toggle() {
    if (busy) return;
    busy = true; open = !open; refresh();
    await lid.tween({ rotation: [0, open ? LID_OPEN : 0, 0] }, 600, 'easeOut');
    busy = false;
  }
  host.media.onChange(refresh);
  refresh();
}
