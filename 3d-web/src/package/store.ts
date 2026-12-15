// The imported packages, kept in IndexedDB (computeum-packages): the manifest, the user's consent for the script, and where the
// package file is (a File System Access handle, read in place, or a Blob copy where handles do not exist). See docs/package-plan.md section 5.
import type { PackageManifest } from './manifest';

export type Consent = 'allowed' | 'declined' | 'none';
export interface PackageRecord {
  /** The manifest id. */
  id: string;
  manifest: PackageManifest;
  /** SHA-256 (hex) of the script as consented to; null for a package with no script. */
  scriptHash: string | null;
  consent: Consent;
  handle?: FileSystemFileHandle;
  /** Used when there is no handle (Safari, Firefox, dropped without a handle). */
  blob?: Blob;
  /** A small data: URL of the icon art, checked at import. */
  icon?: string;
  added: number;
}

const DB = 'computeum-packages', STORE = 'packages';
function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => { r.result.createObjectStore(STORE, { keyPath: 'id' }); };
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}
async function tx<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  try {
    return await new Promise<T>((resolve, reject) => {
      const req = run(db.transaction(STORE, mode).objectStore(STORE));
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  } finally { db.close(); }
}

export const listPackages = () => tx('readonly', (s) => s.getAll() as IDBRequest<PackageRecord[]>).catch(() => [] as PackageRecord[]);
export const getPackage = (id: string) => tx('readonly', (s) => s.get(id) as IDBRequest<PackageRecord | undefined>).catch(() => undefined);
export const putPackage = (rec: PackageRecord) => tx('readwrite', (s) => s.put(rec)).then(() => undefined);
export const deletePackage = (id: string) => tx('readwrite', (s) => s.delete(id)).then(() => undefined);
