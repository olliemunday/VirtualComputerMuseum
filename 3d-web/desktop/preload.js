// Bridges the page to the native backends in main.js as window.computeumNative. Generic: a VM is named by an id
// ('iphone4'); the page's src/vm/native.ts decides which machines use it. Absent on the website.
'use strict';
const { contextBridge, ipcRenderer } = require('electron');

const info = { platform: process.platform, arch: process.arch, electron: process.versions.electron, ...ipcRenderer.sendSync('native:info') };

// Ports from main, by VM key, for startVm calls still waiting for theirs.
const ports = new Map(), waiting = new Map();
ipcRenderer.on('native:port', (e, { key }) => {
  const port = e.ports[0];
  const w = waiting.get(key);
  if (w) { waiting.delete(key); w(port); } else ports.set(key, port);
});
const portFor = (key) => ports.has(key) ? Promise.resolve(ports.get(key)).finally(() => ports.delete(key)) : new Promise((r) => waiting.set(key, r));

function startVm(id, opts = {}) {
  const frameCbs = [], exitCbs = [], logCbs = [], statusCbs = [], audioCbs = [];
  let port = null, stopped = false;
  const queue = [];
  const post = (m) => { if (port) port.postMessage(m); else queue.push(m); };
  ipcRenderer.invoke('native:start', id, opts).then(portFor).then((p) => {
    port = p;
    port.onmessage = ({ data: m }) => {
      switch (m.type) {
        case 'frame':
          for (const cb of frameCbs) { try { cb({ width: m.width, height: m.height, seq: m.seq, data: m.data }); } catch (err) { console.error(err); } }
          port.postMessage({ type: 'ack' });   // ready for the next (main keeps only the newest meanwhile)
          break;
        case 'status': for (const cb of statusCbs) cb({ ticks: m.ticks }); break;
        case 'audio': for (const cb of audioCbs) { try { cb({ sampleRate: m.sampleRate, channels: m.channels, pcm: m.pcm }); } catch (err) { console.error(err); } } break;
        case 'log': for (const cb of logCbs) cb(m.line); break;
        case 'exit': stopped = true; for (const cb of exitCbs) cb({ code: m.code, signal: m.signal, message: m.message }); break;
      }
    };
    port.start();
    for (const m of queue.splice(0)) port.postMessage(m);
  }, (err) => { stopped = true; for (const cb of exitCbs) cb({ code: -1, error: String(err?.message ?? err) }); });

  return {
    onFrame(cb) { frameCbs.push(cb); },
    onExit(cb) { exitCbs.push(cb); },
    onLog(cb) { logCbs.push(cb); },
    onStatus(cb) { statusCbs.push(cb); },
    /** Sound (PS2): { sampleRate, channels, pcm: ArrayBuffer of interleaved s16le }. */
    onAudio(cb) { audioCbs.push(cb); },
    /** phase 0 begin, 1 move, 2 end; x, y 0..32767 across the panel. */
    touch(phase, x, y) { if (!stopped) post({ type: 'touch', phase, x: x | 0, y: y | 0 }); },
    button(buttonId, down) { if (!stopped) post({ type: 'button', id: buttonId, down: !!down }); },
    /** A pad's whole state (PS2): DualShock 2 button bits (1 = pressed), sticks LX | LY << 8 | RX << 16 | RY << 24. */
    pad(port, buttons, sticks) { if (!stopped) post({ type: 'pad', port: port | 0, buttons: buttons >>> 0, sticks: sticks >>> 0 }); },
    /** 1 reset, 2 open tray / eject (docs/native-app-protocol.md). */
    command(commandId) { if (!stopped) post({ type: 'command', id: commandId | 0 }); },
    stop() { if (!stopped) post({ type: 'stop' }); },
  };
}

const deleteDisks = (buildId) => ipcRenderer.invoke('native:delete-disks', buildId);

// Library disk images: media/<itemId>/<name>.img, made sparse by the app (docs/native-storage.md).
const createHdd = (itemId, name, bytes) => ipcRenderer.invoke('native:create-hdd', itemId, name, bytes);
const deleteMedia = (itemId) => ipcRenderer.invoke('native:delete-media', itemId);

// Esc while the mouse is captured: main swallows it (so it can't release the pointer lock) and sends it here.
const escCbs = [];
ipcRenderer.on('native:esc', (e, down) => { for (const cb of escCbs) cb(!!down); });
const setCaptured = (on) => ipcRenderer.send('native:capture', !!on);
const relock = () => ipcRenderer.send('native:relock');
const onEsc = (cb) => { escCbs.push(cb); };

// Remote package images: main downloads and unpacks; progress events are matched by item id and file name.
const fetchWatchers = new Map();
ipcRenderer.on('native:fetch-progress', (e, p) => fetchWatchers.get(`${p.itemId}/${p.name}`)?.(p));
const fetchMedia = (itemId, spec, onProgress) => {
  const key = `${itemId}/${spec.name}`;
  if (onProgress) fetchWatchers.set(key, onProgress);
  return ipcRenderer.invoke('native:fetch-media', itemId, spec).finally(() => fetchWatchers.delete(key));
};
const mediaReady = (itemId, spec) => ipcRenderer.invoke('native:media-ready', itemId, spec);
const deleteDownloads = (itemIds, urls) => ipcRenderer.invoke('native:delete-downloads', itemIds, urls);
contextBridge.exposeInMainWorld('computeumNative', { info, fetchMedia, mediaReady, deleteDownloads, setCaptured, onEsc, relock, startVm, deleteDisks, createHdd, deleteMedia });
