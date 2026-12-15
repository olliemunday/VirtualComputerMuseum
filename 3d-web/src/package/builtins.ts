// Packages shipped with the app (packages/, built by packages/build.py into public/packages/): the retail boxes.
// Their menu icons are inline line art (a package's own icon is a PNG, JPEG or WebP).
export const BUILTIN_PACKAGES: { file: string; icon: string }[] = [
  {
    file: 'windows-31-box.cpkg',
    icon: `<path d="M8 16l7-8h25l-7 8z"/><path d="M33 16l7-8v25l-7 8"/><rect x="8" y="16" width="25" height="25" rx="1"/>`
      + `<path d="M14 22.5h5.5v5H14zM21.5 22.5H27v5h-5.5zM14 29.5h5.5v5H14zM21.5 29.5H27v5h-5.5z"/>`,
  },
  {
    file: 'ms-dos-622.cpkg',
    icon: `<path d="M8 16l7-8h25l-7 8z"/><path d="M33 16l7-8v25l-7 8"/><rect x="8" y="16" width="25" height="25" rx="1"/>`
      + `<path d="M13 22l5 3.5-5 3.5M20.5 30h6"/>`,
  },
  {
    file: 'windows-95-box.cpkg',
    icon: `<path d="M8 16l7-8h25l-7 8z"/><path d="M33 16l7-8v25l-7 8"/><rect x="8" y="16" width="25" height="25" rx="1"/>`
      + `<path d="M13 23c2.5-1.2 4.5-1.2 7 0s4.5 1.2 7 0v10c-2.5 1.2-4.5 1.2-7 0s-4.5-1.2-7 0z"/><path d="M20 23v10M13 28c2.5-1.2 4.5-1.2 7 0s4.5 1.2 7 0"/>`,
  },
  {
    file: 'windows-98-box.cpkg',
    icon: `<path d="M8 16l7-8h25l-7 8z"/><path d="M33 16l7-8v25l-7 8"/><rect x="8" y="16" width="25" height="25" rx="1"/>`
      + `<path d="M14 31l3-9c3-1 7 0 11 2l-3 9c-4-2-8-3-11-2Zm5.5.4 3-9M15.5 26.5c3-1 7 0 11 2"/>`,
  },
  {
    file: 'office-97-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'encarta-95-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'wordperfect-suite-6-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'office-95-standard-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'winfax-pro-9-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'wordperfect-suite-7-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'photoshop-5-jewel-case.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    // A local test package (media[].local): usable only in the desktop app with the disc in its media folder.
    file: 'ps2-gta-vice-city.cpkg',
    icon: `<rect x="8" y="10" width="32" height="28" rx="1.5"/><path d="M13 10v28"/><circle cx="27" cy="24" r="8"/><circle cx="27" cy="24" r="2"/>`,
  },
  {
    file: 'windows-nt-31-disk-case.cpkg',
    icon: `<rect x="8" y="22" width="32" height="19" rx="1"/><path d="M8 22l3-12h26l3 12"/>`
      + `<path d="M14 26v11M18 26v11M22 26v11M26 26v11M30 26v11M34 26v11"/>`,
  },
  {
    file: 'floppy-disk-case.cpkg',
    icon: `<rect x="8" y="22" width="32" height="19" rx="1"/><path d="M8 22l3-12h26l3 12"/>`
      + `<path d="M14 26v11M18 26v11M22 26v11M26 26v11M30 26v11M34 26v11"/>`,
  },
  {
    file: 'mac-system-1-floppy.cpkg',
    icon: `<rect x="11" y="9" width="26" height="30" rx="1.5"/><path d="M17 9v9h14V9M27 11.5v4M16 25h16v14H16z"/>`,
  },
  {
    file: 'apple-ii-dos33-floppy.cpkg',
    icon: `<rect x="8" y="8" width="32" height="32" rx="1.5"/><circle cx="24" cy="24" r="5"/><path d="M22 33h4v7h-4zM11 12h26"/>`,
  },
  {
    file: 'wolfenstein-3d-floppy-pack.cpkg',
    icon: `<rect x="9" y="22" width="30" height="16" rx="2"/><path d="M9 28h30M9 33h30M39 24l4-2M39 36l4 2"/><path d="M14 22v-5h20v5"/>`,
  },
];
