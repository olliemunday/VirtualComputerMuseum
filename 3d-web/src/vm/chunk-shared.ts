// Shared by the chunk worker (chunk-worker.ts), its page client (chunk-fetch.ts) and the emulator worker's disks
// (disk.ts): a disk's byte-per-chunk flags, and the operations of the mailbox between a VM and the chunk worker.

/** A chunk's flag: asked for (the chunk worker is fetching it), or here (read it through the mailbox). */
export const CHUNK_WANTED = 1;
export const CHUNK_READY = 2;

export const CHUNK_OP = { READ: 1, WANT: 2 } as const;
