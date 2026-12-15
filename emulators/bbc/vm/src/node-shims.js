// Stands in for the Node modules (`fs`, `path`, `url`) that jsbeeb's loader.js imports on its Node path.
// A Worker has no `window`, so jsbeeb's `runningInNode` is true there and loadData() reads ROMs with
// fs.readFileSync("public/roms/<name>"). build-bbc-web.sh aliases those three modules to this file, and
// the ROM bytes the page passed (worker.ts puts them in module.FS) are looked up here instead of on disk.
const files = new Map();

/** Make `bytes` readable as `name` (a path relative to jsbeeb's public/ folder, e.g. "roms/os.rom"). */
export function setFile(name, bytes) {
    files.set(normalise(name), bytes);
}
export function hasFile(name) {
    return files.has(normalise(name));
}
export function clearFiles() {
    files.clear();
}

function normalise(path) {
    return String(path).replace(/^(\.\/|\/)+/, "").replace(/^public\//, "");
}

export function existsSync(path) {
    return files.has(normalise(path));
}
export function readFileSync(path) {
    const data = files.get(normalise(path));
    if (!data) throw new Error(`ENOENT: no such file ${path}`);
    return data;
}
export const join = (...parts) => parts.join("/");
export const fileURLToPath = (url) => String(url).replace(/^file:\/\//, "");
export default { existsSync, readFileSync, join, fileURLToPath };
