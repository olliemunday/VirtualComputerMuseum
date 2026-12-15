// Multi-file images: .cue and .gdi track lists, and CloneCD (.ccd + .img + .sub) / Alcohol (.mds + .mdf) siblings.
// Used to group an import into items and to reject a sheet whose tracks are missing. Pure.
import { extensionOf } from './detect';

/** Track file names a .cue references (FILE lines), in order, without duplicates. */
export function parseCue(text: string): string[] {
  const out: string[] = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!/^FILE\s/i.test(line)) continue;
    const rest = line.slice(4).trim();
    let name: string;
    if (rest.startsWith('"')) {
      const end = rest.indexOf('"', 1);
      name = end > 0 ? rest.slice(1, end) : rest.slice(1);
    } else {
      // Unquoted: the name is everything before the last word (the file type), which may itself hold spaces.
      const m = /^(.*\S)\s+\S+$/.exec(rest);
      name = m ? m[1] : rest;
    }
    name = baseName(name);
    if (name && !out.includes(name)) out.push(name);
  }
  return out;
}

/** Track file names a .gdi references: "<count>" then "<track> <lba> <type> <sector size> <file> <offset>" lines. */
export function parseGdi(text: string): string[] {
  const out: string[] = [];
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  for (const line of lines.slice(1)) {
    const m = /^\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))/.exec(line);
    const name = m && baseName(m[1] ?? m[2]);
    if (name && !out.includes(name)) out.push(name);
  }
  return out;
}

/** The part after the last / or \ (sheets written on Windows use backslashes). */
export function baseName(path: string): string {
  return path.replace(/^.*[\\/]/, '');
}

const stem = (name: string) => name.replace(/\.[^.]*$/, '').toLowerCase();

/** A file offered for import; `text` only for sheets (.cue, .gdi). */
export interface ImportFile { name: string; text?: string }
/** One planned item: files[0] is the main file; `missing` names referenced files not offered. */
export interface ImportGroup { files: string[]; missing: string[] }

export const SHEET_EXTENSIONS = ['cue', 'gdi'];
/** Descriptor extension -> sibling extensions with the same stem. */
const SIBLINGS: Record<string, string[]> = { ccd: ['img', 'sub'], mds: ['mdf'] };

/** Whether a file's text must be read for grouping. */
export function isSheet(name: string): boolean {
  return SHEET_EXTENSIONS.includes(extensionOf(name));
}

/**
 * Groups files into items: each sheet with its tracks, each descriptor with its siblings, every other file alone.
 * Track names match case-insensitively. A file used by a group is not also an item of its own.
 */
export function groupImport(files: ImportFile[]): ImportGroup[] {
  const byLower = new Map(files.map((f) => [f.name.toLowerCase(), f.name]));
  const used = new Set<string>();
  const groups: ImportGroup[] = [];
  for (const f of files) {
    const ext = extensionOf(f.name);
    let refs: string[] | null = null;
    if (ext === 'cue') refs = parseCue(f.text ?? '');
    else if (ext === 'gdi') refs = parseGdi(f.text ?? '');
    if (refs) {
      const found: string[] = [], missing: string[] = [];
      for (const r of refs) {
        const hit = byLower.get(r.toLowerCase());
        if (hit) found.push(hit); else missing.push(r);
      }
      if (!refs.length) missing.push('(the sheet names no track files)');
      groups.push({ files: [f.name, ...found], missing });
      used.add(f.name);
      for (const n of found) used.add(n);
    } else if (SIBLINGS[ext]) {
      const sibs = SIBLINGS[ext].map((e) => [...byLower.values()].find((n) => stem(n) === stem(f.name) && extensionOf(n) === e)).filter((n): n is string => !!n);
      const missing = sibs.length ? [] : [`${f.name.replace(/\.[^.]*$/, '')}.${SIBLINGS[ext][0]}`];
      groups.push({ files: [f.name, ...sibs], missing });
      used.add(f.name);
      for (const n of sibs) used.add(n);
    }
  }
  for (const f of files) if (!used.has(f.name)) groups.push({ files: [f.name], missing: [] });
  return groups;
}
