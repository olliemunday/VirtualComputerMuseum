// Shared by the built-in software boxes (Windows 3.1, Windows 95): a retail carton with a lid on a back hinge and two dust
// flaps, items standing in it front to back, each lifted out face up into the hand. build.py puts this in front of the
// package's own main.js. Everything here goes through the `host` API (docs/package-plan.md section 3).
const CLEAR = 0.03;                           // m: lifted items clear the rim by this much
const LAY = [-Math.PI / 2, 0, 0];             // face up, top edge away
const LAY_DISK = [-Math.PI / 2, 0, Math.PI];  // a disk standing shutter-down: spun half a turn, then laid, so the shutter leads away (as the 3.1 disks)

/**
 * cfg: { title, rim, lidOpen, flapOpen, entries: [{ role, label, icon, slot? }] (chooser order; `slot` = a media slot),
 *        moving: [roles whose rest pose is kept], labelNodes: true (nodes `<slot>_label` wear the disk's label), acceptDisks: true (an empty case: a held disk can be put in its next free slot) }.
 * Roles `model` and `lid` are always used; `flapL`, `flapR` too unless cfg.flaps is false.
 */
function createBox(host, cfg) {
  const cache = {}, rest = {};
  const N = (r) => (cache[r] ??= host.node(r));
  const R = (r) => (rest[r] ??= { pos: N(r).position, rot: N(r).rotation });
  const flaps = cfg.flaps !== false ? ['flapL', 'flapR'] : [];   // a case without dust flaps: cfg.flaps = false
  for (const r of ['model', 'lid', ...flaps, ...(cfg.moving || []), ...cfg.entries.map((e) => e.role)]) R(r);
  const rotAt = (role, axis, v) => { const r = R(role).rot.slice(); r[axis] = v; return r; };
  const holdEntries = cfg.entries.filter((e) => !e.slot);
  const slotEntries = cfg.entries.filter((e) => e.slot);
  const where = {};                           // role -> 'in' | 'lifting' | 'hand' | 'out'
  for (const e of holdEntries) where[e.role] = 'in';
  const s = { open: false, busy: false, packing: false };
  const core = { host, N, R, s, where, rotAt, extraTargets: null, isFree: null, onMedia: null, beforePack: null, touched: null, saveExtra: null, restoreExtra: null };
  const slotIn = (id) => host.media.state(id) === 'in';   // (an unbound slot is an empty place)
  // The package's disks lying about (on the table or in the hand, not in a drive): every media slot, the disks in a
  // packet too, not only the box's own entries. Pack away fetches them.
  const looseSlots = () => host.media.list().filter((m) => m.state === 'out' && !m.inDrive);
  core.slotIn = slotIn;
  // An empty case (cfg.labelNodes): each disk's label node (role `<slot>_label`) wears the drawn label of the disk in that place, once there is one.
  const labelled = {};
  const applyLabels = () => {
    if (!cfg.labelNodes) return;
    for (const e of slotEntries) if (!labelled[e.slot] && host.media.state(e.slot) !== 'unbound') { labelled[e.slot] = true; N(e.slot + '_label').map = host.media.label(e.slot); }
  };
  const lifted = (role) => { const p = R(role).pos.slice(); p[1] = cfg.rim + N(role).size[1] / 2 + CLEAR; return p; };
  const entry = (role) => cfg.entries.find((e) => e.role === role);
  const touched = () => s.open || looseSlots().length > 0 || holdEntries.some((e) => where[e.role] !== 'in') || !!(core.touched && core.touched());

  // ---- The box chooser ----
  function boxChooser() {
    const rows = cfg.entries.filter((e) => (e.slot ? slotIn(e.slot) : where[e.role] === 'in'))
      .map((e) => ({ id: e.slot ? 'slot:' + e.slot : e.role, label: e.label, icon: e.icon, node: N(e.role) }));
    const actions = [];
    if (touched()) actions.push({ label: 'Pack away', onClick: () => packAway() });
    if (!rows.length && s.open) actions.push({ label: 'Close the box', onClick: () => { if (!s.busy) closeBox(); } });
    actions.push({ label: 'Remove from table', onClick: () => host.remove() });
    return {
      title: rows.length ? 'In the box' : cfg.title, anchor: N('lid'), rows, actions,
      onPick: (id) => {
        if (id.startsWith('slot:')) { host.chooser(null); takeSlot(id.slice(5)); }
        else pickItem(id, true);
      },
    };
  }
  const showChooser = () => { if (s.open) host.chooser(boxChooser()); else host.chooser(null); };
  core.showChooser = showChooser;

  // ---- Lid and flaps ----
  async function openBox(chooser = true) {
    s.open = true; s.busy = true; refresh();
    const t = [N('lid').tween({ rotation: rotAt('lid', 0, cfg.lidOpen) }, 600, 'easeOut')];
    await host.wait(350);
    if (!flaps.length) { await Promise.all(t); s.busy = false; refresh(); if (chooser) showChooser(); return; }
    t.push(N('flapL').tween({ rotation: rotAt('flapL', 2, cfg.flapOpen) }, 450, 'easeOut'));
    await host.wait(50);
    t.push(N('flapR').tween({ rotation: rotAt('flapR', 2, -cfg.flapOpen) }, 450, 'easeOut'));
    await Promise.all(t);
    s.busy = false; refresh();
    if (chooser) showChooser();
  }
  async function closeBox() {
    s.open = false; s.busy = true; host.chooser(null); refresh();
    const t = [];
    if (flaps.length) {
      t.push(N('flapL').tween({ rotation: R('flapL').rot }, 400, 'easeOut'));
      await host.wait(50);
      t.push(N('flapR').tween({ rotation: R('flapR').rot }, 400, 'easeOut'));
      await host.wait(250);
    }
    t.push(N('lid').tween({ rotation: R('lid').rot }, 550, 'easeOut'));
    await Promise.all(t);
    s.busy = false; refresh();
  }

  // ---- Items out of the box and back ----
  async function pickItem(role, fromChooser) {
    if (s.busy || !s.open || where[role] !== 'in') return;
    s.busy = true; host.chooser(null); where[role] = 'lifting'; refresh();
    const n = N(role), e = entry(role);
    await n.tween({ position: lifted(role) }, 400, 'easeOut');
    await n.reparent(null);                   // the table's frame: the hand moves it from here
    where[role] = 'hand'; s.busy = false;
    host.hold(n, {
      label: e.label, rest: n.size[2] / 2 + 0.0004, rotation: LAY,
      onPlace: () => { where[role] = 'out'; refresh(); if (fromChooser) showChooser(); },
      onCancel: () => returnItem(role, fromChooser),
    });
    refresh();
  }
  async function returnItem(role, reopen) {
    if (s.packing) return;
    s.busy = true;
    const n = N(role);
    await n.reparent(N('model'));
    where[role] = 'in';
    await n.tween({ position: lifted(role), rotation: R(role).rot }, 450, 'easeOut');
    await n.tween({ position: R(role).pos }, 400, 'easeOut');
    s.busy = false; refresh();
    if (reopen) showChooser();
  }

  // A disk standing in the box: lifted clear of the rim and laid face up (as the 3.1 packet's disks are) before its image goes
  // to the hand, so the held disk is flat. It goes back to its place, hidden, for when the disk returns.
  async function takeSlot(slot) {
    if (s.busy || !s.open || !slotIn(slot)) return;
    const role = slotEntries.find((e) => e.slot === slot).role, n = N(role);
    s.busy = true; host.chooser(null); refresh();
    await n.tween({ position: lifted(role), rotation: cfg.diskLay || LAY_DISK }, 400, 'easeOut');
    host.media.take(slot);
    await host.wait(400);
    if (host.media.state(slot) === 'out') { n.position = R(role).pos; n.rotation = R(role).rot; }
    else await n.tween({ position: R(role).pos, rotation: R(role).rot }, 300, 'easeOut');   // nothing was taken: back in
    s.busy = false; refresh();
  }

  // ---- Pack away ----
  async function packAway() {
    if (s.packing) return;
    s.packing = true; host.letGo(); host.chooser(null);
    await host.wait(150);
    if (!s.open) await openBox(false);
    s.busy = true; refresh();
    if (core.beforePack) await core.beforePack();
    // Only what is free goes back: an item whose disk is out in a drive (`core.isFree`) stays where it is.
    const away = holdEntries.filter((e) => where[e.role] !== 'in' && (!core.isFree || core.isFree(e.role))).reverse();
    await Promise.all(away.map(async (e, k) => {
      await host.wait(k * 180);
      const n = N(e.role);
      await n.reparent(N('model'));
      await n.tween({ position: lifted(e.role), rotation: R(e.role).rot }, 600, 'easeOut');
      await n.tween({ position: R(e.role).pos }, 450, 'easeOut');
      where[e.role] = 'in';
    }));
    // Disks lying about fly back into their places (one in a drive stays there: say so).
    const loose = looseSlots();
    for (const m of loose) host.media.putAway(m.id);
    if (loose.length) await host.wait(800);
    await closeBox();
    s.packing = false; s.busy = false; refresh();
    const inDrive = host.media.list().filter((m) => m.state === 'out' && m.inDrive);
    if (inDrive.length) host.notice(inDrive.map((m) => m.label).join(' and ') + (inDrive.length > 1 ? ' are' : ' is') + ' still in the drive: eject it to pack it away');
  }
  core.packAway = packAway;

  // ---- What the pointer does ----
  function refresh() {
    const t = {};
    const model = N('model');
    t.model = s.open
      ? { hint: 'Click for the contents · drag to move', click: () => { if (!s.busy) showChooser(); }, drag: model, highlight: model }
      : { hint: 'Click to open the box · drag to move', click: () => { if (!s.busy) openBox(); }, drag: model, highlight: model };
    for (const e of cfg.entries) {
      if (e.slot) {
        if (s.open && slotIn(e.slot)) t[e.role] = { hint: 'Click to take out the ' + e.label, click: () => takeSlot(e.slot), highlight: N(e.role) };
        continue;
      }
      const w = where[e.role];
      if (w === 'in' && s.open) t[e.role] = { hint: 'Click to take out the ' + e.label, click: () => pickItem(e.role, false), highlight: N(e.role) };
      else if (w === 'out') t[e.role] = { hint: 'Drag to move', drag: N(e.role) };
    }
    if (core.extraTargets) core.extraTargets(t);
    if (cfg.acceptDisks) host.media.accept(s.open && !s.packing);   // an open case takes any disk aimed at it
    for (const role in t) host.target(N(role), t[role]);
    host.actions(touched() ? [{ label: 'Pack away ' + cfg.title, onClick: () => packAway() }] : []);
    save();
  }
  core.refresh = refresh;
  host.media.onChange(() => { applyLabels(); if (core.onMedia) core.onMedia(); refresh(); });

  // ---- Kept across reloads ----
  // The lid, what is out on the table (the app keeps where each lies) and the package's own state (core.saveExtra).
  // Something in the hand or on its way goes back in the box.
  let restoring = false, lastSaved = '';
  function save() {
    if (restoring || s.packing) return;
    const w = {};
    for (const e of holdEntries) w[e.role] = where[e.role] === 'out' ? 'out' : 'in';
    const data = { open: s.open, where: w, extra: core.saveExtra ? core.saveExtra() : null };
    const key = JSON.stringify(data);
    if (key !== lastSaved) { lastSaved = key; host.save(data); }
  }
  async function restore() {
    const sv = host.saved, d = sv && sv.data;
    if (!d) return;
    restoring = true; s.busy = true;
    if (d.open) {
      s.open = true;
      N('lid').rotation = rotAt('lid', 0, cfg.lidOpen);
      if (flaps.length) { N('flapL').rotation = rotAt('flapL', 2, cfg.flapOpen); N('flapR').rotation = rotAt('flapR', 2, -cfg.flapOpen); }
    }
    const poses = sv.poses || {};
    for (const e of holdEntries) {
      const pose = poses[e.role];
      if (!d.where || d.where[e.role] !== 'out' || !pose) continue;
      const n = N(e.role);
      await n.reparent(null);
      n.position = pose.position; n.rotation = pose.rotation;
      where[e.role] = 'out';
    }
    if (core.restoreExtra && d.extra) core.restoreExtra(d.extra);
    restoring = false; s.busy = false;
  }
  core.start = async () => { applyLabels(); refresh(); await restore(); refresh(); };
  return core;
}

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
