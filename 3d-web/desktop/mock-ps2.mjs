// A stand-in for the PlayStation 2 emulator that speaks its NFB1 protocol (docs/native-app-protocol.md, "PlayStation 2")
// on fd 3, for testing the desktop app without the real core: COMPUTEUM_NATIVE_MOCK=1 npm start -- --machine ps2.
// Run by Electron's Node (ELECTRON_RUN_AS_NODE). It draws a test pattern at 640 x 448 that switches to 512 x 448 every
// 4 s (as games do), a pad diagram for port 0 (each pressed button lights), both sticks' positions, and a mark per
// reset; it sends a 440 Hz tone on AUDIO while Cross is held (silence otherwise). Exits on EOF, like the real one.
import net from 'node:net';

const MAGIC = 0x3142464e, RATE = 48000, CHUNK = 480;   // 10 ms of 48 kHz stereo per AUDIO message
const fd = Number(process.env.COMPUTEUM_NFB_FD ?? 3);
const sock = new net.Socket({ fd, readable: true, writable: true });
const say = (s) => process.stderr.write(`mock-ps2: ${s}\n`);
say(`args ${process.argv.slice(2).join(' ')}`);

const H = 448;
let W = 640, px = Buffer.alloc(W * H * 4), seq = 0, tick = 0, resets = 0, tray = false;
const pads = [{ buttons: 0, sticks: 0x80808080 }, { buttons: 0, sticks: 0x80808080 }];
// Bit order (DualShock 2): Select, L3, R3, Start, Up, Right, Down, Left, L2, R2, L1, R1, Triangle, Circle, Cross, Square.
const CROSS = 14;
// Where each button is drawn, in a 640-wide layout (scaled to the current width): [x, y, w, h].
const LAYOUT = [
  [250, 300, 40, 20], [190, 360, 30, 30], [420, 360, 30, 30], [350, 300, 40, 20],    // Select L3 R3 Start
  [110, 210, 30, 30], [140, 240, 30, 30], [110, 270, 30, 30], [80, 240, 30, 30],      // Up Right Down Left
  [80, 120, 70, 22], [490, 120, 70, 22], [80, 150, 70, 22], [490, 150, 70, 22],       // L2 R2 L1 R1
  [510, 205, 30, 30], [545, 240, 30, 30], [510, 275, 30, 30], [475, 240, 30, 30],     // Triangle Circle Cross Square
];
const COLOURS = [[200, 200, 200], [200, 200, 200], [200, 200, 200], [200, 200, 200],
  [255, 255, 255], [255, 255, 255], [255, 255, 255], [255, 255, 255],
  [255, 160, 0], [255, 160, 0], [255, 220, 0], [255, 220, 0],
  [40, 220, 150], [240, 60, 70], [90, 140, 255], [230, 120, 220]];

function rect(x0, y0, w, h, r, g, b) {
  x0 = Math.round(x0); y0 = Math.round(y0); w = Math.round(w); h = Math.round(h);
  for (let y = Math.max(0, y0); y < Math.min(H, y0 + h); y++)
    for (let x = Math.max(0, x0); x < Math.min(W, x0 + w); x++) { const o = (y * W + x) * 4; px[o] = r; px[o + 1] = g; px[o + 2] = b; px[o + 3] = 255; }
}
function draw() {
  const k = W / 640;   // the layout squeezes with the width, as a 512-wide mode does on a TV
  // Colour bars across the top, a different background per width so the switch is plain.
  if (W === 640) rect(0, 0, W, H, 16, 20, 40); else rect(0, 0, W, H, 40, 16, 24);
  const bars = [[255, 255, 255], [255, 255, 0], [0, 255, 255], [0, 255, 0], [255, 0, 255], [255, 0, 0], [0, 0, 255]];
  bars.forEach((c, i) => rect(i * W / 7, 0, W / 7 + 1, 60, ...c));
  // Width marker: a row of 32-pixel ticks, so 640 vs 512 can be counted.
  for (let x = 0; x < W; x += 32) rect(x, 64, 2, x % 128 ? 6 : 14, 255, 255, 255);
  // Seconds bar, so frames keep coming.
  rect(20, 90, (tick % 30) * (W - 40) / 30, 8, 180, 180, 180);
  for (let i = 0; i < resets; i++) rect(20 + i * 20, 104, 14, 10, 255, 128, 0);   // one per reset
  if (tray) rect(W - 60, 104, 40, 10, 255, 255, 0);                               // tray open
  const pad = pads[0];
  LAYOUT.forEach(([x, y, w, h], bit) => {
    const on = (pad.buttons >>> bit) & 1, [r, g, b] = COLOURS[bit];
    rect(x * k, y, w * k, h, on ? r : r * 0.18, on ? g : g * 0.18, on ? b : b * 0.18);
  });
  // Sticks: a box each, a dot where the stick is.
  const stick = (cx, sx, sy) => {
    rect((cx - 40) * k, 330, 80 * k, 80, 50, 50, 60);
    rect((cx - 40 + sx / 255 * 72) * k, 330 + sy / 255 * 72, 8 * k, 8, 255, 255, 255);
  };
  const s = pad.sticks >>> 0;
  stick(250, s & 255, (s >>> 8) & 255);
  stick(390, (s >>> 16) & 255, (s >>> 24) & 255);
  if (pad.buttons & (1 << CROSS)) rect(300 * k, 230, 40 * k, 40, 90, 140, 255);   // "tone on"
}
function send(type, payload) {
  const head = Buffer.alloc(12);
  head.writeUInt32LE(MAGIC, 0); head.writeUInt32LE(type, 4); head.writeUInt32LE(payload.length, 8);
  sock.write(Buffer.concat([head, payload]));
}
setInterval(() => {
  draw();
  const h = Buffer.alloc(12);
  h.writeUInt32LE(W, 0); h.writeUInt32LE(H, 4); h.writeUInt32LE(++seq, 8);
  if (sock.writableLength < W * H * 8) send(1, Buffer.concat([h, px]));   // never queue up: drop the frame
}, 1000 / 30);
setInterval(() => {
  tick++;
  if (tick % 4 === 0) { W = W === 640 ? 512 : 640; px = Buffer.alloc(W * H * 4); say(`resolution ${W}x${H}`); }
  const s = Buffer.alloc(12); s.writeUInt32LE(tick, 0); send(2, s);
}, 1000);
// Sound: 10 ms chunks, paced by the clock. A tone while Cross is held on port 0, else silence (still sent, as the SPU2 does).
let phase = 0, sent = 0;
const t0 = Date.now();
setInterval(() => {
  const due = Math.floor((Date.now() - t0) / 1000 * RATE / CHUNK);
  const tone = (pads[0].buttons >>> CROSS) & 1;
  for (; sent < due; sent++) {
    const b = Buffer.alloc(8 + CHUNK * 4);
    b.writeUInt32LE(RATE, 0); b.writeUInt32LE(2, 4);
    for (let i = 0; i < CHUNK; i++) {
      const v = tone ? Math.round(Math.sin(phase) * 8000) : 0;
      phase += 2 * Math.PI * 440 / RATE;
      b.writeInt16LE(v, 8 + i * 4); b.writeInt16LE(v, 10 + i * 4);
    }
    if (sock.writableLength < 1 << 20) send(3, b);
  }
}, 10);

let pending = Buffer.alloc(0);
sock.on('data', (d) => {
  pending = Buffer.concat([pending, d]);
  while (pending.length >= 16) {
    const [kind, a, b, c] = [0, 4, 8, 12].map((o) => pending.readUInt32LE(o));
    pending = pending.subarray(16);
    if (kind === 3 && a < 2) {
      if (pads[a].buttons !== b) say(`pad ${a} buttons 0x${b.toString(16)}`);
      pads[a] = { buttons: b, sticks: c };
    } else if (kind === 4) {
      say(`command ${a}`);
      if (a === 1) { resets++; tray = false; } else if (a === 2) tray = !tray;
    }
  }
});
sock.on('end', () => { say('EOF, exiting'); process.exit(0); });
sock.on('error', (e) => { say(e.message); process.exit(1); });
