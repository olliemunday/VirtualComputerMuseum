// The desk keyboard (the Apple Pro Keyboard in front of the iMac G4): its keys move and type.
//
//  - Click a key to press it: it goes down while held and the key goes to the Mac (onKey). The
//    modifiers (Shift, Control, Option, Command) latch instead: click one, then the key to use it
//    with; it lets go after that key, or when clicked again. Caps Lock locks down like the real one.
//  - show(code, down) moves a key without sending anything: used to mirror typing that goes to the
//    Mac while the keyboard is captured.
//
// Keys are the keyboard's child meshes named key_<name> (key_a, key_f1, key_shift_left, ...), or, for a model
// named its own way, <prefix><name> with a table of names (KeyNames; the NeXT keyboard's NeXT_Keyboard_Key_*).
import * as THREE from 'three';
import { playKey } from './key-sound';

const TRAVEL = 0.003;    // metres a key goes down

/**
 * key_<name> -> KeyboardEvent.code (as src/vm/adb-keys.ts knows it), for the names that are not
 * simply a letter, digit or F-key.
 */
const NAMED: Record<string, string> = {
  grave: 'Backquote', minus: 'Minus', equals: 'Equal', delete: 'Backspace', tab: 'Tab',
  bracket_left: 'BracketLeft', bracket_right: 'BracketRight', backslash: 'Backslash',
  caps_lock: 'CapsLock', semicolon: 'Semicolon', quote: 'Quote', return: 'Enter',
  shift_left: 'ShiftLeft', shift_right: 'ShiftRight', comma: 'Comma', period: 'Period', slash: 'Slash',
  control_left: 'ControlLeft', control_right: 'ControlRight', option_left: 'AltLeft', option_right: 'AltRight',
  command_left: 'MetaLeft', command_right: 'MetaRight', space: 'Space', esc: 'Escape',
  arrow_up: 'ArrowUp', arrow_down: 'ArrowDown', arrow_left: 'ArrowLeft', arrow_right: 'ArrowRight',
  help: 'Help', home: 'Home', page_up: 'PageUp', forward_delete: 'Delete', end: 'End', page_down: 'PageDown',
  num_clear: 'NumLock', num_equals: 'NumpadEqual', num_divide: 'NumpadDivide', num_multiply: 'NumpadMultiply',
  num_minus: 'NumpadMinus', num_plus: 'NumpadAdd', num_enter: 'NumpadEnter', num_decimal: 'NumpadDecimal',
  mute: 'AudioVolumeMute', volume_down: 'AudioVolumeDown', volume_up: 'AudioVolumeUp',
  eject: 'Eject',   // the VM routes it to the DVD drive's eject button (src/vm/host.ts)
};
/** Other codes browsers use for the same keys. */
const ALIASES: Record<string, string> = {
  OSLeft: 'MetaLeft', OSRight: 'MetaRight', VolumeMute: 'AudioVolumeMute', VolumeDown: 'AudioVolumeDown',
  VolumeUp: 'AudioVolumeUp', Insert: 'Help', NumpadSubtract: 'NumpadMinus', NumpadClear: 'NumLock',
};
const MODIFIERS = new Set(['ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight', 'AltLeft', 'AltRight', 'MetaLeft', 'MetaRight']);

/**
 * Keys named <prefix><name>: names -> KeyboardEvent.code, null for a key that is not typed (the NeXT's Power
 * key is the machine's power button). Single letters and digits need no entry; KP_<digit> is the keypad.
 */
export type KeyNames = { prefix: string; names: Record<string, string | null> };

/** The Acorn A3010's own keyboard (acorn-a3010.glb: key_<name>, lower case). Copy is End, Break is Pause, £ and
 * keypad # have codes of their own for Arculator (src/vm/pc-keys.ts ARCULATOR_KEY_CODES). */
export const A3010_KEY_NAMES: KeyNames = {
  prefix: 'key_',
  names: {
    alt: 'AltLeft', ralt: 'AltRight', ctrl: 'ControlLeft', rctrl: 'ControlRight', shift: 'ShiftLeft', rshift: 'ShiftRight',
    capslock: 'CapsLock', tab: 'Tab', return: 'Enter', space: 'Space', backspace: 'Backspace', esc: 'Escape',
    grave: 'Backquote', minus: 'Minus', equal: 'Equal', pound: 'IntlYen', backslash: 'Backslash',
    bracketleft: 'BracketLeft', bracketright: 'BracketRight', semicolon: 'Semicolon', quote: 'Quote',
    comma: 'Comma', period: 'Period', slash: 'Slash',
    print: 'PrintScreen', scrolllock: 'ScrollLock', break: 'Pause',
    insert: 'Insert', home: 'Home', pageup: 'PageUp', delete: 'Delete', copy: 'End', pagedown: 'PageDown',
    up: 'ArrowUp', down: 'ArrowDown', left: 'ArrowLeft', right: 'ArrowRight',
    numlock: 'NumLock', kp_divide: 'NumpadDivide', kp_multiply: 'NumpadMultiply', kp_hash: 'NumpadHash',
    kp_minus: 'NumpadSubtract', kp_plus: 'NumpadAdd', kp_enter: 'NumpadEnter', kp_period: 'NumpadDecimal',
    ...Object.fromEntries(Array.from({ length: 10 }, (_, i) => [`kp_${i}`, `Numpad${i}`])),
    ...Object.fromEntries(Array.from({ length: 12 }, (_, i) => [`f${i + 1}`, `F${i + 1}`])),
  },
};

/** The NeXT keyboard (next-cube.glb). Brightness and volume map to the codes next-keys.ts sends for them. */
export const NEXT_KEY_NAMES: KeyNames = {
  prefix: 'NeXT_Keyboard_Key_',
  names: {
    Alt_L: 'AltLeft', Alt_R: 'AltRight', Command_L: 'MetaLeft', Command_R: 'MetaRight', Control: 'ControlLeft',
    Shift_L: 'ShiftLeft', Shift_R: 'ShiftRight', Backslash: 'Backslash', Backspace: 'Backspace',
    BracketLeft: 'BracketLeft', BracketRight: 'BracketRight', Comma: 'Comma', Equal: 'Equal', Esc: 'Escape',
    Grave: 'Backquote', Minus: 'Minus', Period: 'Period', Quote: 'Quote', Return: 'Enter', Semicolon: 'Semicolon',
    Slash: 'Slash', Space: 'Space', Tab: 'Tab', Up: 'ArrowUp', Down: 'ArrowDown', Left: 'ArrowLeft', Right: 'ArrowRight',
    Bright_Up: 'PageUp', Bright_Down: 'PageDown', Volume_Up: 'AudioVolumeUp', Volume_Down: 'AudioVolumeDown',
    KP_Decimal: 'NumpadDecimal', KP_Divide: 'NumpadDivide', KP_Enter: 'NumpadEnter', KP_Equal: 'NumpadEqual',
    KP_Minus: 'NumpadMinus', KP_Multiply: 'NumpadMultiply', KP_Plus: 'NumpadAdd',
    Power: null,
  },
};

/** The Macintosh 128K's own keyboard (apple-macintosh-128k.glb): bare nodes named for the legend, all at the model's root.
 * '/' is the key after ] (backslash), '?' the slash key, '+' the equals key; Enter is the keypad one; Start is the key
 * left of the space bar (the Command key). Letters and digits need no entry. */
export const MAC_128K_KEY_NAMES: KeyNames = {
  prefix: '',
  names: {
    '~': 'Backquote', '-': 'Minus', '+': 'Equal', '[': 'BracketLeft', ']': 'BracketRight', '/': 'Backslash',
    ';': 'Semicolon', "'": 'Quote', '<': 'Comma', '>': 'Period', '?': 'Slash',
    Tab: 'Tab', Backspace: 'Backspace', CapLock: 'CapsLock', Return: 'Enter', Enter: 'NumpadEnter', Space: 'Space',
    Shift: 'ShiftRight', 'Shift.001': 'ShiftLeft', Option: 'AltRight', 'Option.001': 'AltLeft', Start: 'MetaLeft',
  },
};

/**
 * The Apple II's own keyboard (apple-ii.glb: key_<name>, under 'keyboard'), typed into the //e as PC keys. ':' is
 * IntlRo, a key of its own in emulators/apple2/vm/src/keys.rs (':' and '*'); RESET is Pause, which main.ts turns
 * into the VM's reset; REPT is ScrollLock, which the //e ignores (the key moves, nothing is typed). Shifted digits
 * give the PC's symbols (Shift-2 is '@', not the II's '"').
 */
export const APPLE_II_KEY_NAMES: KeyNames = {
  prefix: 'key_',
  names: {
    colon: 'IntlRo', minus: 'Minus', reset: 'Pause', esc: 'Escape', rept: 'ScrollLock', return: 'Enter',
    control_left: 'ControlLeft', semicolon: 'Semicolon', arrow_left: 'ArrowLeft', arrow_right: 'ArrowRight',
    shift_left: 'ShiftLeft', shift_right: 'ShiftRight', comma: 'Comma', period: 'Period', slash: 'Slash', space: 'Space',
  },
};

/**
 * The TRS-80 Model I's own keyboard (radioshack-trs-80.glb: key_<name> under 'clavier'), typed into the emulator as PC keys
 * (emulators/trs80/vm/src/trs80-worker-entry.js types by the character, as a US PC keyboard prints it). Its ':' and '@' keys
 * have codes of their own (pc-keys.ts TRS80_KEY_CODES); BREAK is Pause (Escape would leave the keyboard capture), CLEAR is Home.
 * Shifted digits follow the PC's legends (Shift 2 is @, not the Model I's "), as with the Apple II.
 */
export const TRS80_KEY_NAMES: KeyNames = {
  prefix: 'key_',
  names: {
    colon: 'IntlRo', at: 'IntlYen', minus: 'Minus', semicolon: 'Semicolon', comma: 'Comma', period: 'Period', slash: 'Slash',
    break: 'Pause', clear: 'Home', return: 'Enter', space: 'Space', shift_left: 'ShiftLeft', shift_right: 'ShiftRight',
    arrow_up: 'ArrowUp', arrow_down: 'ArrowDown', arrow_left: 'ArrowLeft', arrow_right: 'ArrowRight',
    num_decimal: 'NumpadDecimal', num_enter: 'NumpadEnter',
    ...Object.fromEntries(Array.from({ length: 10 }, (_, i) => [`num_${i}`, `Numpad${i}`])),
  },
};

function namedCodeFor(name: string, table: KeyNames): string | null | undefined {
  if (name in table.names) return table.names[name];
  if (/^[A-Za-z]$/.test(name)) return `Key${name.toUpperCase()}`;
  if (/^[0-9]$/.test(name)) return `Digit${name}`;
  const kp = /^KP_(\d)$/.exec(name);
  if (kp) return `Numpad${kp[1]}`;
  return undefined;
}

function codeFor(name: string): string | undefined {
  if (name in NAMED) return NAMED[name];
  if (/^[a-z]$/.test(name)) return `Key${name.toUpperCase()}`;
  if (/^[0-9]$/.test(name)) return `Digit${name}`;
  if (/^f\d+$/.test(name)) return name.toUpperCase();
  const num = /^num_(\d)$/.exec(name);
  if (num) return `Numpad${num[1]}`;
  return undefined;
}

export type DeskKeyboard = {
  /** Show a key up or down (by KeyboardEvent.code) without sending it anywhere. */
  show(code: string, down: boolean): void;
  /** Let go of every key (shown and latched; latched modifiers are released through onKey). */
  releaseAll(): void;
  /** Changes whenever a key moves (for redrawing shadows). */
  readonly version: number;
  dispose(): void;
};

/**
 * @param keyboard  the keyboard; its key_* children are the keys
 * @param occluders things that can be in front of it (the machine, the mouse)
 * @param onKey     a key clicked down or let go of (KeyboardEvent.code)
 */
export function initDeskKeyboard(keyboard: THREE.Object3D, occluders: THREE.Object3D[], camera: THREE.Camera,
  canvas: HTMLCanvasElement, onKey: (down: boolean, code: string) => void, keyNames?: KeyNames): DeskKeyboard {
  type Key = { mesh: THREE.Mesh; code: string; rest: THREE.Vector3; down: number };   // down: how many reasons
  const keys: Key[] = [];
  const byCode = new Map<string, Key>();
  const byMesh = new Map<THREE.Object3D, Key>();
  keyboard.traverse((o) => {
    if (!(o as THREE.Mesh).isMesh) return;
    let code: string | null | undefined;
    if (keyNames) {
      if (!o.name.startsWith(keyNames.prefix)) return;
      code = namedCodeFor(o.name.slice(keyNames.prefix.length), keyNames);
      if (code === null) return;   // not a typing key
    } else {
      const m = /^key_(.+)$/.exec(o.name);
      if (!m) return;
      code = codeFor(m[1]);
    }
    if (code === undefined) { console.warn(`Keyboard: no key code for ${o.name}`); return; }
    const k: Key = { mesh: o as THREE.Mesh, code, rest: o.position.clone(), down: 0 };
    keys.push(k);
    byMesh.set(o, k);
    if (code) byCode.set(code, k);
  });

  // Straight down in the world, in the keys' parent's space.
  keyboard.updateMatrixWorld(true);
  const travel = new THREE.Vector3();
  const setTravel = (k: Key) => {
    const parent = k.mesh.parent!;
    const a = parent.worldToLocal(k.mesh.getWorldPosition(new THREE.Vector3()));
    const b = parent.worldToLocal(k.mesh.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, -TRAVEL, 0)));
    return travel.subVectors(b, a);
  };

  let version = 0;
  /** One more (or one fewer) reason for the key to be down: clicked, latched, typed. */
  let quiet = false;   // releasing everything at once makes no sound
  const hold = (k: Key, down: boolean) => {
    const was = k.down > 0;
    k.down = Math.max(0, k.down + (down ? 1 : -1));
    if (was === k.down > 0) return;
    if (!quiet) playKey(k.down > 0);
    k.mesh.position.copy(k.rest);
    if (k.down) k.mesh.position.add(setTravel(k));
    k.mesh.updateMatrixWorld(true);
    version++;
  };

  // ---- Clicking keys -------------------------------------------------------------------------
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const meshes = keys.map((k) => k.mesh);
  const hitKey = (e: PointerEvent): Key | null => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const hit = raycaster.intersectObjects(meshes, false)[0];
    if (!hit) return null;
    const first = raycaster.intersectObjects(occluders, true)[0];
    if (first && first.distance < hit.distance) return null;
    return byMesh.get(hit.object) ?? null;
  };

  let pressed: { key: Key; id: number } | null = null;
  const latched = new Set<Key>();
  let capsLocked: Key | null = null;
  let hover = false;
  const listeners = new AbortController();
  const { signal } = listeners;

  const send = (down: boolean, k: Key) => { if (k.code) onKey(down, k.code); };
  const unlatchAll = () => { for (const k of latched) { send(false, k); hold(k, false); } latched.clear(); };

  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || pressed) return;
    const k = hitKey(e);
    if (!k) return;
    e.stopImmediatePropagation();   // keep OrbitControls out of it
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already-ended pointer */ }
    if (MODIFIERS.has(k.code)) {
      // Latch, or let go if already latched.
      if (latched.delete(k)) { send(false, k); hold(k, false); } else { latched.add(k); hold(k, true); send(true, k); }
      return;
    }
    if (k.code === 'CapsLock') {
      // Locks down on one press, comes up on the next (and the Mac sees it held while locked).
      if (capsLocked) { capsLocked = null; send(false, k); hold(k, false); } else { capsLocked = k; hold(k, true); send(true, k); }
      return;
    }
    pressed = { key: k, id: e.pointerId };
    hold(k, true);
    send(true, k);
  }, { capture: true, signal });

  const up = (e: PointerEvent) => {
    if (!pressed || e.pointerId !== pressed.id) return;
    const k = pressed.key;
    pressed = null;
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    send(false, k);
    hold(k, false);
    unlatchAll();   // the modifiers applied to that key
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });

  // Registered after the arm's, power button's and desk mouse's handlers, which set the cursor first.
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const over = !!hitKey(e);
    if (over) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = over;
  }, { signal });

  // ---- Mirroring typing ----------------------------------------------------------------------
  const typed = new Set<Key>();
  return {
    show(code, down) {
      const k = byCode.get(ALIASES[code] ?? code) ?? byCode.get(code);
      if (!k || typed.has(k) === down) return;
      if (down) typed.add(k); else typed.delete(k);
      hold(k, down);
    },
    releaseAll() {
      quiet = true;
      if (pressed) { send(false, pressed.key); hold(pressed.key, false); pressed = null; }
      unlatchAll();
      if (capsLocked) { send(false, capsLocked); hold(capsLocked, false); capsLocked = null; }
      for (const k of typed) hold(k, false);
      typed.clear();
      quiet = false;
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      for (const k of keys) { k.mesh.position.copy(k.rest); k.down = 0; }
      if (hover) canvas.style.cursor = '';
    },
  };
}
