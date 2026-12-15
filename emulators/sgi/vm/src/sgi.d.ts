// The worker module for the SGI Indigo2 (IRIS): see sgi.js. Called by 3d-web's src/vm/worker.ts.
declare const createModule: (module: Record<string, unknown>) => Promise<void>;
export default createModule;
