// KeyboardEvent.code -> PC scan code as 86Box's keyboard_input() takes it: scan code set 1 (XT), with
// the E0-prefixed (extended) keys as 0x100 | code. Same values as 86Box's SDL frontend
// (external-sources/86Box/src/unix/sdl_main.c, sdl_to_xt). The Mac's Command keys are the Windows keys.
export const PC_KEY_CODES: Record<string, number> = {
  Escape: 0x01, Digit1: 0x02, Digit2: 0x03, Digit3: 0x04, Digit4: 0x05, Digit5: 0x06, Digit6: 0x07,
  Digit7: 0x08, Digit8: 0x09, Digit9: 0x0a, Digit0: 0x0b, Minus: 0x0c, Equal: 0x0d, Backspace: 0x0e,
  Tab: 0x0f, KeyQ: 0x10, KeyW: 0x11, KeyE: 0x12, KeyR: 0x13, KeyT: 0x14, KeyY: 0x15, KeyU: 0x16,
  KeyI: 0x17, KeyO: 0x18, KeyP: 0x19, BracketLeft: 0x1a, BracketRight: 0x1b, Enter: 0x1c,
  ControlLeft: 0x1d, KeyA: 0x1e, KeyS: 0x1f, KeyD: 0x20, KeyF: 0x21, KeyG: 0x22, KeyH: 0x23,
  KeyJ: 0x24, KeyK: 0x25, KeyL: 0x26, Semicolon: 0x27, Quote: 0x28, Backquote: 0x29, ShiftLeft: 0x2a,
  Backslash: 0x2b, KeyZ: 0x2c, KeyX: 0x2d, KeyC: 0x2e, KeyV: 0x2f, KeyB: 0x30, KeyN: 0x31, KeyM: 0x32,
  Comma: 0x33, Period: 0x34, Slash: 0x35, ShiftRight: 0x36, NumpadMultiply: 0x37, AltLeft: 0x38,
  Space: 0x39, CapsLock: 0x3a, F1: 0x3b, F2: 0x3c, F3: 0x3d, F4: 0x3e, F5: 0x3f, F6: 0x40, F7: 0x41,
  F8: 0x42, F9: 0x43, F10: 0x44, NumLock: 0x45, ScrollLock: 0x46,
  Numpad7: 0x47, Numpad8: 0x48, Numpad9: 0x49, NumpadSubtract: 0x4a, Numpad4: 0x4b, Numpad5: 0x4c,
  Numpad6: 0x4d, NumpadAdd: 0x4e, Numpad1: 0x4f, Numpad2: 0x50, Numpad3: 0x51, Numpad0: 0x52,
  NumpadDecimal: 0x53, IntlBackslash: 0x56, F11: 0x57, F12: 0x58,
  NumpadEnter: 0x11c, ControlRight: 0x11d, NumpadDivide: 0x135, PrintScreen: 0x137, AltRight: 0x138,
  Home: 0x147, ArrowUp: 0x148, PageUp: 0x149, ArrowLeft: 0x14b, ArrowRight: 0x14d, End: 0x14f,
  ArrowDown: 0x150, PageDown: 0x151, Insert: 0x152, Delete: 0x153,
  MetaLeft: 0x15b, MetaRight: 0x15c, ContextMenu: 0x15d,
};

// Arculator (the A3010) takes the PC codes plus three keys a PC has no place for, sent by the A3010 model's own
// keys (machines.ts A3010_KEY_NAMES). Not PC scan codes: emulators/acorn/vm/src/arculator_web.c sdl_code() maps them.
export const ARCULATOR_KEY_CODES: Record<string, number> = { ...PC_KEY_CODES, IntlYen: 0x7d, NumpadHash: 0x7e, Pause: 0x145 };

// The Apple //e (apple2) takes the PC codes plus the Apple II keyboard's ':' key (desk-keyboard.ts APPLE_II_KEY_NAMES),
// IntlRo: its set-1 code 0x73, which emulators/apple2/vm/src/keys.rs types as ':' (shifted '*').
export const APPLE2_KEY_CODES: Record<string, number> = { ...PC_KEY_CODES, IntlRo: 0x73 };

// The TRS-80 Model I (trs80) takes the PC codes plus the model keyboard's own keys (desk-keyboard.ts TRS80_KEY_NAMES): its
// ':' and '@' keys (IntlRo 0x73, IntlYen 0x7d: no PC key of that position types them unshifted) and BREAK (Pause; Escape
// would leave the keyboard capture, so F12 types it too: emulators/trs80/vm/src/trs80-worker-entry.js).
export const TRS80_KEY_CODES: Record<string, number> = { ...PC_KEY_CODES, IntlRo: 0x73, IntlYen: 0x7d, Pause: 0x145 };
