// Line icons for the machines, drawn on a 48x48 grid with currentColor strokes. Used by the landing
// page and the machine picker. A machine without an entry gets a generic desktop.
const S = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';

const ICONS: Record<string, string> = {
  // iMac G4: dome base, arm, flat panel
  g4: `<circle cx="24" cy="38" r="8" /><path d="M24 30v-3"/><rect x="9" y="7" width="30" height="21" rx="10.5" ry="10.5"/><circle cx="24" cy="17.5" r="6"/>`,
  // iMac G3: translucent egg
  g3: `<path d="M10 22c0-9 5-16 14-16s14 7 14 16c0 9-4 18-14 18S10 31 10 22z"/><rect x="15" y="12" width="18" height="14" rx="3"/><path d="M19 43h10"/>`,
  'mac-128k': `<rect x="12" y="5" width="24" height="38" rx="3"/><rect x="16" y="9" width="16" height="13" rx="2"/><path d="M18 33h12M21 38h6"/>`,
  'imac-2009': `<rect x="6" y="7" width="36" height="24" rx="2"/><path d="M6 27h36M24 31v6M15 41l3-4h12l3 4z"/>`,
  iphone: `<rect x="14" y="4" width="20" height="40" rx="4"/><rect x="17" y="10" width="14" height="22" rx="1"/><circle cx="24" cy="38" r="2"/>`,
  'apple-ii': `<rect x="14" y="5" width="20" height="14" rx="2"/><path d="M10 32l4-11h20l4 11z"/><rect x="6" y="32" width="36" height="10" rx="2"/><path d="M12 37h24"/>`,
  'lisa-ii': `<rect x="12" y="4" width="24" height="26" rx="3"/><rect x="16" y="8" width="16" height="12" rx="1.5"/><path d="M18 26h12M12 34h24v8H12zM18 38h12"/>`,
  'sony-psp': `<rect x="4" y="14" width="40" height="20" rx="8"/><rect x="15" y="17" width="18" height="14" rx="1.5"/><path d="M9 24h4M11 22v4M37 22h.1M35 24h.1M39 24h.1M37 26h.1"/>`,
  // GameCube: the cube with its handle and disc lid
  gamecube: `<path d="M12 10h24v4H12z"/><rect x="8" y="14" width="32" height="28" rx="3"/><circle cx="24" cy="26" r="7"/><path d="M14 37h5"/>`,
  playstation: `<path d="M5 18l19-8 19 8v14l-19 8-19-8z"/><path d="M5 18l19 8 19-8M24 26v14"/><circle cx="24" cy="18" r="3"/>`,
  'commodore-64': `<rect x="4" y="26" width="40" height="14" rx="2"/><path d="M9 31h30M9 35h30"/><rect x="14" y="6" width="20" height="16" rx="2"/><path d="M18 12h12"/>`,
  // PET 2001: wedge case with the screen above, keyboard and cassette deck in the sloped front
  'commodore-pet': `<path d="M8 42h32l-3-30H11z"/><rect x="15" y="15" width="18" height="12" rx="2"/><path d="M10 33h20M10 37h20M33 33h4v5h-4z"/>`,
  'ibm-pc-5150': `<rect x="6" y="26" width="36" height="10" rx="1.5"/><path d="M12 31h8M30 31h8"/><rect x="15" y="7" width="18" height="15" rx="2"/><path d="M24 22v4M8 41h32"/>`,
  'pc-tower': `<rect x="5" y="14" width="14" height="28" rx="2"/><path d="M8 20h8M8 24h8"/><circle cx="12" cy="36" r="1.5"/><rect x="23" y="8" width="20" height="16" rx="3"/><path d="M33 24v5M27 30h12"/>`,
};

// A processor: a square package with pins along each side.
const CHIP = `<rect x="12" y="12" width="24" height="24" rx="2"/><rect x="18" y="18" width="12" height="12" rx="1"/><path d="M18 12V6M24 12V6M30 12V6M18 42v-6M24 42v-6M30 42v-6M12 18H6M12 24H6M12 30H6M42 18h-6M42 24h-6M42 30h-6"/>`;
const GENERIC = `<rect x="8" y="8" width="32" height="22" rx="2"/><path d="M24 30v6M15 40h18"/>`;

export function machineIcon(id: string, size = 48): string {
  const icon = ICONS[id] ?? (id.startsWith('intel-') ? CHIP : GENERIC);
  return `<svg width="${size}" height="${size}" viewBox="0 0 48 48" ${S} aria-hidden="true">${icon}</svg>`;
}
