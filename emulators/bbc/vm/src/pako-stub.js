// archive.js imports pako to unzip disc and ROM archives. Images reach the worker unzipped, so it is never used.
const unavailable = () => {
    throw new Error("zip and gzip images are not supported in the BBC worker: unpack them first");
};
export const inflate = unavailable;
export const inflateRaw = unavailable;
export const ungzip = unavailable;
