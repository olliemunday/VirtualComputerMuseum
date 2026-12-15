// The iPod (1st generation) as a working toy: a 160x128 monochrome LCD with the 1G's menus, a click wheel you
// drag round to scroll, the five buttons, and the hold switch. No real firmware runs here (display-only machine):
// the menus are a small imitation, and "music" is a few public-domain tunes played by a WebAudio synth.
//
// Parts (public/apple-ipod-1g.glb): Screen (the LCD quad), Wheel, Button_Menu / Button_Back (previous) /
// Button_Forward (next) / Button_PlayPause / Button_Select, HoldSwitch + HoldSwitch_Indicator.
import * as THREE from 'three';

const W = 160, H = 128, SCALE = 1;             // the real LCD: 160 x 128 pixels, 2 inch, monochrome with a backlight
const PX = 6;                                  // texture pixels per LCD pixel (5 lit + 1 dark gap between pixels)
const LEVELS = 4;                              // grey levels the panel shows
const ROW = 16, ROWS = 7;                      // 16 px header + 7 rows of 16 px = 128
const CLICK_MAX_MOVE = 6;                      // px: more than this between down and up is a drag, not a press
const WHEEL_STEP = 0.5;                        // radians of wheel travel per menu step (~29 degrees)
const BACKLIGHT: [string, number][] = [['Off', 0], ['1 Sec', 1], ['2 Sec', 2], ['3 Sec', 3], ['5 Sec', 5], ['Always On', Infinity]];
const PRESS_DEPTH = 0.0007;                    // m a button sinks
const LCD_BG = '#c5d1b4', LCD_INK = '#1a2415', LCD_DIM = '#a4b093';

type Song = { title: string; artist: string; album: string; notes: [number | null, number][]; bpm: number };
// Semitones above middle C; null is a rest. Beats are quarter notes.
const ODE: [number | null, number][] = [
  [4, 1], [4, 1], [5, 1], [7, 1], [7, 1], [5, 1], [4, 1], [2, 1], [0, 1], [0, 1], [2, 1], [4, 1], [4, 1.5], [2, 0.5], [2, 2],
  [4, 1], [4, 1], [5, 1], [7, 1], [7, 1], [5, 1], [4, 1], [2, 1], [0, 1], [0, 1], [2, 1], [4, 1], [2, 1.5], [0, 0.5], [0, 2]];
const ELISE: [number | null, number][] = [
  [16, 0.5], [15, 0.5], [16, 0.5], [15, 0.5], [16, 0.5], [11, 0.5], [14, 0.5], [12, 0.5], [9, 1.5], [null, 0.5],
  [0, 0.5], [4, 0.5], [9, 0.5], [11, 1.5], [null, 0.5], [4, 0.5], [8, 0.5], [11, 0.5], [12, 1.5], [null, 0.5],
  [16, 0.5], [15, 0.5], [16, 0.5], [15, 0.5], [16, 0.5], [11, 0.5], [14, 0.5], [12, 0.5], [9, 1.5], [null, 0.5],
  [0, 0.5], [4, 0.5], [9, 0.5], [11, 1.5], [null, 0.5], [4, 0.5], [12, 0.5], [11, 0.5], [9, 2]];
const TWINKLE: [number | null, number][] = [
  [0, 1], [0, 1], [7, 1], [7, 1], [9, 1], [9, 1], [7, 2], [5, 1], [5, 1], [4, 1], [4, 1], [2, 1], [2, 1], [0, 2],
  [7, 1], [7, 1], [5, 1], [5, 1], [4, 1], [4, 1], [2, 2], [7, 1], [7, 1], [5, 1], [5, 1], [4, 1], [4, 1], [2, 2],
  [0, 1], [0, 1], [7, 1], [7, 1], [9, 1], [9, 1], [7, 2], [5, 1], [5, 1], [4, 1], [4, 1], [2, 1], [2, 1], [0, 2]];
const SONGS: Song[] = [
  { title: 'Ode to Joy', artist: 'Beethoven', album: 'Public Domain', notes: ODE, bpm: 120 },
  { title: 'Fur Elise', artist: 'Beethoven', album: 'Public Domain', notes: ELISE, bpm: 130 },
  { title: 'Twinkle, Twinkle', artist: 'Mozart', album: 'Public Domain', notes: TWINKLE, bpm: 110 },
];
const songLength = (s: Song) => s.notes.reduce((t, n) => t + n[1], 0) * 60 / s.bpm;

const APPLE_LOGO = 'M788.1 340.9c-5.8 4.5-108.2 62.2-108.2 190.5 0 148.4 130.3 200.9 134.2 202.2-.6 3.2-20.7 71.9-68.7 141.9-42.8 61.6-87.5 123.1-155.5 123.1s-85.5-39.5-164-39.5c-76.5 0-103.7 40.8-165.9 40.8s-105.6-57-155.5-127C46.7 790.7 0 663 0 541.8c0-194.4 126.4-297.5 250.8-297.5 66.1 0 121.2 43.4 162.7 43.4 39.5 0 101.1-46 176.3-46 28.5 0 130.9 2.6 198.3 99.2zm-234-181.5c31.1-36.9 53.1-88.1 53.1-139.3 0-7.1-.6-14.3-1.9-20.1-50.6 1.9-110.8 33.7-147.1 75.8-28.5 32.4-55.1 83.6-55.1 135.5 0 7.8 1.3 15.6 1.9 18.1 3.2.6 8.4 1.3 13.6 1.3 45.4 0 102.5-30.4 135.5-71.3z';   // 814 x 1000 units

type Item = { label: string; sub?: () => Page; run?: () => void; value?: () => string };
type Page =
  | { kind: 'list'; title: string; items: Item[]; sel: number; top: number }
  | { kind: 'now' }
  | { kind: 'clock' }
  | { kind: 'text'; title: string; lines: string[] }
  | { kind: 'boot' };

export type Ipod = { dispose(): void };
export type IpodOptions = { wake: (ms?: number) => void };

export function initIpod(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement, opts: IpodOptions): Ipod | null {
  const node = (n: string) => { let f: THREE.Object3D | undefined; model.traverse((o) => { if (((o.userData?.name as string | undefined) ?? o.name) === n) f = o; }); return f; };
  const screen = node('Screen') as THREE.Mesh | undefined, wheel = node('Wheel');
  if (!screen || !wheel) return null;
  const buttons = {
    menu: node('Button_Menu'), back: node('Button_Back'), forward: node('Button_Forward'),
    play: node('Button_PlayPause'), select: node('Button_Select'),
  };
  const hold = node('HoldSwitch'), holdMark = node('HoldSwitch_Indicator');
  const ac = new AbortController();
  const { signal } = ac;

  // ---------------------------------------------------------------- the LCD
  // The UI is drawn at the panel's own 160 x 128 and then shown the way the LCD does: every pixel snapped to one of
  // four greys and laid out as its own square, with the thin dark gaps of the pixel grid between them.
  const cv = document.createElement('canvas');
  cv.width = W * SCALE; cv.height = H * SCALE;
  const g = cv.getContext('2d', { willReadFrequently: true })!;
  const panel = document.createElement('canvas');
  panel.width = W * PX; panel.height = H * PX;
  const pg = panel.getContext('2d')!;
  const tex = new THREE.CanvasTexture(panel);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false;                       // glTF UVs: v runs down
  tex.anisotropy = 8;
  // The click wheel and buttons read a touch whiter: a little self-light through their own texture.
  const lifted = new Set<THREE.Material>();
  model.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (!m || !(m instanceof THREE.MeshStandardMaterial) || lifted.has(m) || !/^iPod_(Wheel_Buttons|White_Button|Small_Parts)$/.test(m.name)) return;
    lifted.add(m);
    m.emissive.setScalar(0.34); m.emissiveIntensity = 1;
    m.needsUpdate = true;
  });
  const oldMat = screen.material as THREE.Material;
  const lcd = new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: new THREE.Color(0xffffff), emissiveIntensity: 0.7, roughness: 0.55, metalness: 0 });
  screen.material = lcd;

  let blIdx = 4;                 // Backlight Timer setting (5 Sec)
  let sleepIdx = 0, clicker = true, repeat = 0, shuffle = false;
  const blSecs = () => BACKLIGHT[blIdx][1];
  let backlightUntil = performance.now() + blSecs() * 1000;
  let lit = true;                // currently lit
  const setLit = (on: boolean) => { lit = on; lcd.emissiveIntensity = on ? 0.7 : 0.12; };
  const touch = () => { backlightUntil = performance.now() + blSecs() * 1000; if (!lit && blSecs() > 0) setLit(true); };

  // ---------------------------------------------------------------- audio
  let ctx: AudioContext | null = null;
  const audio = () => ctx ??= new AudioContext();
  const click = () => {
    if (!clicker) return;
    try {
      const a = audio(), o = a.createOscillator(), v = a.createGain();
      o.type = 'square'; o.frequency.value = 2400;
      v.gain.setValueAtTime(0.025, a.currentTime); v.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + 0.012);
      o.connect(v).connect(a.destination); o.start(); o.stop(a.currentTime + 0.015);
    } catch { /* no audio */ }
  };
  let songIndex = 0, playing = false, songPos = 0;     // songPos: seconds into the song
  let anchor = 0;                                      // audio time at which songPos was 0 while playing
  let scheduledTo = 0;                                 // notes starting before this song time are scheduled
  let noteIdx = 0, noteTime = 0, sources: OscillatorNode[] = [];
  const midi = (s: number) => 261.63 * 2 ** (s / 12);
  const scheduleAhead = () => {
    if (!playing) return;
    const a = audio(), song = SONGS[songIndex], spb = 60 / song.bpm;
    const horizon = a.currentTime - anchor + 0.4;
    while (noteIdx < song.notes.length && noteTime < horizon) {
      const [semi, beats] = song.notes[noteIdx], dur = beats * spb;
      if (semi !== null && noteTime >= songPos - 0.001) {
        const o = a.createOscillator(), v = a.createGain(), t0 = anchor + noteTime;
        o.type = 'triangle'; o.frequency.value = midi(semi);
        v.gain.setValueAtTime(0.0001, t0); v.gain.exponentialRampToValueAtTime(0.18, t0 + 0.012);
        v.gain.exponentialRampToValueAtTime(0.0001, t0 + Math.max(0.05, dur * 0.95));
        o.connect(v).connect(a.destination); o.start(t0); o.stop(t0 + dur);
        sources.push(o); o.onended = () => { sources = sources.filter((s) => s !== o); };
      }
      noteTime += dur; noteIdx++;
    }
    scheduledTo = noteTime;
  };
  const startSong = (i: number, from = 0) => {
    stopSources();
    songIndex = (i + SONGS.length) % SONGS.length; songPos = from;
    const a = audio(); void a.resume();
    anchor = a.currentTime - from; noteIdx = 0; noteTime = 0; playing = true;
    scheduleAhead();
  };
  const stopSources = () => { for (const o of sources) { try { o.stop(); } catch { /* ended */ } } sources = []; };
  const pause = () => { if (!playing) return; songPos = audio().currentTime - anchor; playing = false; stopSources(); };
  const resume = () => { if (playing) return; startSong(songIndex, songPos); };
  const nowPos = () => (playing ? audio().currentTime - anchor : songPos);

  // ---------------------------------------------------------------- menus
  const list = (title: string, items: Item[]): Page => ({ kind: 'list', title, items, sel: 0, top: 0 });
  const songItems = (): Item[] => SONGS.map((s, i) => ({ label: s.title, run: () => { startSong(i); push({ kind: 'now' }); } }));
  // Strings and values are the firmware's own (osos.bin string table). The menu order and nesting are inferred.
  const cycle = (names: string[], get: () => number, set: (n: number) => void) =>
    ({ value: () => names[get()], run: () => set((get() + 1) % names.length) });
  const mainMenu = (): Page => list('iPod', [
    { label: 'Playlists', sub: () => list('Playlists', [{ label: 'Demo Tunes', sub: () => list('Demo Tunes', [{ label: 'Play All', run: () => { startSong(0); push({ kind: 'now' }); } }, ...songItems()]) }]) },
    { label: 'Artists', sub: () => list('Artists', [{ label: 'Beethoven', sub: () => list('Beethoven', songItems().slice(0, 2)) }, { label: 'Mozart', sub: () => list('Mozart', songItems().slice(2)) }]) },
    { label: 'Songs', sub: () => list('Songs', songItems()) },
    { label: 'Settings', sub: () => list('Settings', [
      { label: 'About', sub: () => ({ kind: 'text', title: 'About', lines: ['S/N  Computeum', 'Version  1.0', 'Capacity  5 GB', 'Songs  ' + SONGS.length] }) },
      { label: 'Contrast', ...cycle(['Low', 'Medium', 'High'], () => contrast, (n) => { contrast = n; }) },
      { label: 'Backlight Timer', ...cycle(BACKLIGHT.map((b) => b[0]), () => blIdx, (n) => { blIdx = n; touch(); }) },
      { label: 'Sleep Timer', ...cycle(['Off', '5 Minutes', '10 Minutes', '15 Minutes', '30 Minutes', '60 Minutes'], () => sleepIdx, (n) => { sleepIdx = n; }) },
      { label: 'Clicker', ...cycle(['On', 'Off'], () => (clicker ? 0 : 1), (n) => { clicker = n === 0; }) },
      { label: 'Repeat', ...cycle(['Off', 'One', 'All'], () => repeat, (n) => { repeat = n; }) },
      { label: 'Shuffle', ...cycle(['Off', 'Songs'], () => (shuffle ? 1 : 0), (n) => { shuffle = n === 1; }) },
      { label: 'Language', value: () => 'English' },
      { label: 'Reset All Settings', run: () => { contrast = 2; blIdx = 4; sleepIdx = 0; clicker = true; repeat = 0; shuffle = false; touch(); } },
    ]) },
  ]);
  const stack: Page[] = [{ kind: 'boot' }];
  let page: Page = stack[0];
  const push = (p: Page) => { stack.push(p); page = p; draw(); };
  const popPage = () => { if (stack.length > 1) { stack.pop(); page = stack[stack.length - 1]; draw(); } };
  setTimeout(() => { stack[0] = mainMenu(); page = stack[0]; draw(); opts.wake(); }, 4000);

  // ---------------------------------------------------------------- drawing
  g.imageSmoothingEnabled = false;
  const font = (px: number, bold = false) => `${bold ? 'bold ' : ''}${px * SCALE}px "Geneva", "Helvetica Neue", Helvetica, Arial, sans-serif`;
  // The iPod's own Chicago 12 bitmap font (extracted from the user's firmware; local only). Until it loads, or if
  // the files are absent, text falls back to a canvas font.
  type Chicago = { ascent: number; glyphs: Record<string, number[]>; bits: Uint8Array; w: number; h: number };
  let chicago: Chicago | null = null;
  void (async () => {
    try {
      const [meta, img] = await Promise.all([
        fetch('/vms/apple-ipod-1g/chicago.json').then((r) => (r.ok ? r.json() : Promise.reject())),
        new Promise<HTMLImageElement>((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = '/vms/apple-ipod-1g/chicago.png'; }),
      ]);
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
      const cx = c.getContext('2d')!; cx.drawImage(img, 0, 0);
      const d = cx.getImageData(0, 0, c.width, c.height).data, bits = new Uint8Array(c.width * c.height);
      for (let i = 0; i < bits.length; i++) bits[i] = d[i * 4] < 128 ? 1 : 0;
      chicago = { ascent: meta.ascent, glyphs: meta.glyphs, bits, w: c.width, h: c.height };
      if (!signal.aborted) draw();
    } catch { /* keep the fallback font */ }
  })();
  let logo: { w: number; h: number; rows: string[] } | null = null;
  fetch('/vms/apple-ipod-1g/logo.json').then((r) => (r.ok ? r.json() : null)).then((j) => { if (j && !signal.aborted) { logo = j; if (page.kind === 'boot') draw(); } }).catch(() => { /* vector fallback */ });
  let icons: { battery: string[]; chevron: string[]; lock?: string[]; speaker?: string[]; speakerWaves?: string[] } | null = null;
  fetch('/vms/apple-ipod-1g/icons.json').then((r) => (r.ok ? r.json() : null)).then((j) => { if (j && !signal.aborted) { icons = j; draw(); } }).catch(() => { /* vector fallback */ });
  const sprite = (rows: string[], x: number, y: number, color: string) => {
    g.fillStyle = color;
    rows.forEach((row, ry) => { for (let rx = 0; rx < row.length; rx++) if (row[rx] !== '0') g.fillRect((x + rx) * SCALE, (y + ry) * SCALE, SCALE, SCALE); });
  };
  const mix = (t: number) => `rgb(${Math.round(bgR + (inkR - bgR) * t)},${Math.round(bgG + (inkG - bgG) * t)},${Math.round(bgB + (inkB - bgB) * t)})`;
  const bitmapText = (f: Chicago, s: string, x: number, y: number, scale: number, color: string, align: CanvasTextAlign) => {
    const gl = [...s].map((ch) => f.glyphs[String(ch.codePointAt(0))] ?? f.glyphs['63'] ?? f.glyphs['32']);
    const width = gl.reduce((a, q) => a + q[2], 0) * scale;
    let pen = Math.round(x - (align === 'center' ? width / 2 : align === 'right' ? width : 0));
    const top = Math.round(y - 8.5 * scale);
    g.fillStyle = color;
    for (const [gx, gw, adv, xoff] of gl) {
      for (let row = 0; row < f.h; row++) for (let col = 0; col < gw; col++) {
        if (f.bits[row * f.w + gx + col]) g.fillRect(pen + (xoff + col) * scale, top + row * scale, scale, scale);
      }
      pen += adv * scale;
    }
  };
  const text = (s: string, x: number, y: number, px: number, color: string, align: CanvasTextAlign = 'left', bold = false) => {
    if (chicago) { bitmapText(chicago, s, x * SCALE, y * SCALE, px >= 26 ? Math.round(px / 14) : 1, color, align); return; }
    g.font = font(px, bold); g.fillStyle = color; g.textAlign = align; g.textBaseline = 'middle';
    g.fillText(s, x * SCALE, y * SCALE);
  };
  const rect = (x: number, y: number, w: number, h: number, color: string) => { g.fillStyle = color; g.fillRect(x * SCALE, y * SCALE, w * SCALE, h * SCALE); };
  const clock = () => { const d = new Date(), p = (n: number) => String(n).padStart(2, '0'); return [`${p(d.getHours())}:${p(d.getMinutes())}`, p(d.getSeconds()), d.toDateString()]; };
  const fmt = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
  const header = (title: string) => {
    rect(0, 0, W, ROW, LCD_BG); rect(0, ROW - 1, W, 1, LCD_INK);
    text(title, W / 2, 8, 11, LCD_INK, 'center', true);
    if (playing) { g.fillStyle = LCD_INK; g.beginPath(); g.moveTo(5 * SCALE, 4 * SCALE); g.lineTo(5 * SCALE, 12 * SCALE); g.lineTo(11 * SCALE, 8 * SCALE); g.fill(); }
    if (icons) { sprite(icons.battery, 135, 3, LCD_INK); return; }
    g.strokeStyle = LCD_INK; g.lineWidth = SCALE; g.strokeRect(137 * SCALE, 4.5 * SCALE, 16 * SCALE, 7 * SCALE);
    rect(153, 6.5, 2, 3, LCD_INK); rect(139, 6.5, 12, 3, LCD_INK);
  };
  let contrast = 2;                                    // 0 low .. 2 high: how dark the darkest pixel gets
  const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const [bgR, bgG, bgB] = hex(LCD_BG), [inkR, inkG, inkB] = hex(LCD_INK);
  const present = () => {
    const d = g.getImageData(0, 0, W, H).data;
    const depth = [0.55, 0.78, 1][contrast];
    const shade = Array.from({ length: LEVELS }, (_, l) => {
      const t = (l / (LEVELS - 1)) * depth;
      return `rgb(${Math.round(bgR + (inkR - bgR) * t)},${Math.round(bgG + (inkG - bgG) * t)},${Math.round(bgB + (inkB - bgB) * t)})`;
    });
    pg.fillStyle = `rgb(${Math.round(bgR * 0.62)},${Math.round(bgG * 0.64)},${Math.round(bgB * 0.58)})`;   // the grid between pixels
    pg.fillRect(0, 0, panel.width, panel.height);
    const span = bgG - inkG;
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const t = Math.min(1, Math.max(0, 1.7 * (bgG - d[(y * W + x) * 4 + 1]) / span));   // thin strokes need a push to reach full ink
        pg.fillStyle = shade[Math.round(t * (LEVELS - 1))];
        pg.fillRect(x * PX, y * PX, PX - 1, PX - 1);
      }
    }
    tex.needsUpdate = true;
  };
  function draw() {
    rect(0, 0, W, H, LCD_BG);
    if (page.kind === 'boot') {
      // The startup screen: the firmware's own Apple logo bitmap (2 bits per pixel), centred; the vector logo until it loads.
      if (logo) {
        const x0 = Math.round((W - logo.w) / 2), y0 = Math.round((H - logo.h) / 2);
        const tone = [0, 0.35, 0.68, 1];
        logo.rows.forEach((row, y) => { for (let x = 0; x < logo!.w; x++) { const v = +row[x]; if (v) { g.fillStyle = mix(tone[v]); g.fillRect((x0 + x) * SCALE, (y0 + y) * SCALE, SCALE, SCALE); } } });
      } else {
        const k = 34 / 1000;
        g.save(); g.translate((W - 814 * k) / 2 * SCALE, (H - 1000 * k) / 2 * SCALE); g.scale(k * SCALE, k * SCALE);
        g.fillStyle = LCD_INK; g.fill(new Path2D(APPLE_LOGO)); g.restore();
      }
    } else if (page.kind === 'list') {
      header(page.title);
      const p = page;
      for (let r = 0; r < ROWS; r++) {
        const i = p.top + r; if (i >= p.items.length) break;
        const it = p.items[i], y = ROW + r * ROW, on = i === p.sel;
        if (on) rect(0, y, W, ROW, LCD_INK);
        const c = on ? LCD_BG : LCD_INK;
        text(it.label, 6, y + 8.5, 11, c);
        if (it.value) text(it.value(), W - 6, y + 8.5, 11, c, 'right');
        else if (it.sub) {
          if (icons) sprite(icons.chevron, W - 10, y + 3, c);
          else { g.fillStyle = c; g.beginPath(); g.moveTo((W - 10) * SCALE, (y + 4) * SCALE); g.lineTo((W - 10) * SCALE, (y + 12) * SCALE); g.lineTo((W - 5) * SCALE, (y + 8) * SCALE); g.fill(); }
        }
      }
    } else if (page.kind === 'now') {
      header('Now Playing');
      const s = SONGS[songIndex], len = songLength(s), t = Math.min(nowPos(), len);
      text(`${songIndex + 1} of ${SONGS.length}`, 6, 28, 9, LCD_INK);
      text(s.title, W / 2, 52, 13, LCD_INK, 'center', true);
      text(s.artist, W / 2, 70, 11, LCD_INK, 'center');
      text(s.album, W / 2, 84, 10, LCD_INK, 'center');
      rect(10, 100, 140, 8, LCD_DIM); g.strokeStyle = LCD_INK; g.lineWidth = SCALE; g.strokeRect(10 * SCALE, 100 * SCALE, 140 * SCALE, 8 * SCALE);
      rect(10, 100, 140 * (t / len), 8, LCD_INK);
      text(fmt(t), 10, 119, 9, LCD_INK); text('-' + fmt(len - t), 150, 119, 9, LCD_INK, 'right');
    } else if (page.kind === 'clock') {
      header('Clock');
      const [hm, sec, date] = clock();
      text(hm, 66, 62, 34, LCD_INK, 'center', true); text(sec, 126, 70, 16, LCD_INK, 'center');
      text(date, W / 2, 100, 11, LCD_INK, 'center');
    } else {
      header(page.title);
      page.lines.forEach((l, i) => text(l, W / 2, 34 + i * 14, 11, LCD_INK, 'center', i === 0));
    }
    if (holdOn) { // the lock icon of a held iPod, in the header beside the battery (position inferred)
      if (icons?.lock) { rect(120, 2, 12, 12, LCD_BG); sprite(icons.lock, 122, 3, LCD_INK); }
      else { rect(2, 114, 22, 12, LCD_INK); text('HOLD', 13, 120.5, 8, LCD_BG, 'center', true); }
    }
    present();
    opts.wake();
  }

  // ---------------------------------------------------------------- input actions
  let holdOn = false;
  const cur = (): Page & { kind: 'list' } | null => (page.kind === 'list' ? page : null);
  const scroll = (dir: number) => {
    const p = cur();
    if (p) {
      const n = Math.max(0, Math.min(p.items.length - 1, p.sel + dir));
      if (n === p.sel) return;
      p.sel = n;
      if (p.sel < p.top) p.top = p.sel; else if (p.sel >= p.top + ROWS) p.top = p.sel - ROWS + 1;
      click(); draw();
    }
  };
  const press = (b: 'menu' | 'back' | 'forward' | 'play' | 'select') => {
    if (holdOn) return;
    touch();
    if (b === 'menu') { popPage(); return; }
    if (b === 'select') {
      const p = cur();
      if (p) { const it = p.items[p.sel]; if (it.sub) push(it.sub()); else if (it.run) { it.run(); draw(); } }
      else if (page.kind === 'now') { /* select: nothing on the 1G's now playing screen */ }
      return;
    }
    if (b === 'play') {
      if (playing) pause(); else if (stack.length > 1 || page.kind !== 'boot') { resume(); if (!playing) startSong(songIndex); }
      draw(); return;
    }
    if (b === 'forward') { startSong(songIndex + 1); draw(); return; }
    if (b === 'back') { if (nowPos() > 3) startSong(songIndex); else startSong(songIndex - 1); draw(); }
  };

  // ---------------------------------------------------------------- 3D input
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const meshesOf = (o?: THREE.Object3D) => { const m: THREE.Mesh[] = []; o?.traverse((c) => { if ((c as THREE.Mesh).isMesh) m.push(c as THREE.Mesh); }); return m; };
  const targets: { id: string; meshes: THREE.Mesh[] }[] = [
    { id: 'menu', meshes: meshesOf(buttons.menu) }, { id: 'back', meshes: meshesOf(buttons.back) },
    { id: 'forward', meshes: meshesOf(buttons.forward) }, { id: 'play', meshes: meshesOf(buttons.play) },
    { id: 'select', meshes: meshesOf(buttons.select) }, { id: 'hold', meshes: meshesOf(hold) }, { id: 'wheel', meshes: meshesOf(wheel) },
  ];
  const pick = (e: PointerEvent): string | null => {
    // Nothing can be pressed from behind: the camera must be on the iPod's front side of its face.
    if (camera.position.clone().sub(wheelCenterW).dot(fwdW) <= 0) return null;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    let best: string | null = null, bestD = Infinity;
    for (const t of targets) {
      const h = ray.intersectObjects(t.meshes, false)[0];
      if (h && h.distance < bestD) { bestD = h.distance; best = t.id; }
    }
    return best;
  };

  // Wheel: turns about the model's front axis (+z) through its own centre.
  model.updateMatrixWorld(true);
  const wheelBox = new THREE.Box3().setFromObject(wheel);
  const wheelCenterW = wheelBox.getCenter(new THREE.Vector3());
  const modelQ = model.getWorldQuaternion(new THREE.Quaternion());
  const fwdW = new THREE.Vector3(0, 0, 1).applyQuaternion(modelQ);       // out of the iPod's face
  const upW = new THREE.Vector3(0, 1, 0).applyQuaternion(modelQ);
  const rightW = new THREE.Vector3().crossVectors(upW, fwdW).normalize();
  const wheelPivot = new THREE.Group();
  wheel.parent!.add(wheelPivot);
  wheelPivot.position.copy(wheel.parent!.worldToLocal(wheelCenterW.clone()));
  wheelPivot.attach(wheel);
  const facePlane = new THREE.Plane().setFromNormalAndCoplanarPoint(fwdW, wheelCenterW);
  const hitPlane = new THREE.Vector3();
  const angleAt = (e: PointerEvent): number | null => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    if (!ray.ray.intersectPlane(facePlane, hitPlane)) return null;
    const d = hitPlane.sub(wheelCenterW);
    return Math.atan2(d.dot(upW), d.dot(rightW));      // counter-clockwise seen from the front
  };
  let wheelAngle = 0;                                   // how far the wheel node is turned (rad, ccw)
  const turnWheel = (a: number) => {
    wheelAngle = a;
    const axisL = fwdW.clone().applyQuaternion(wheelPivot.parent!.getWorldQuaternion(new THREE.Quaternion()).invert());
    wheelPivot.quaternion.setFromAxisAngle(axisL, a);
    wheelPivot.updateMatrixWorld(true);
  };

  // Buttons sink along -fwd while pressed.
  const rest = new Map<THREE.Object3D, THREE.Vector3>();
  const sink = (o: THREE.Object3D | undefined, down: boolean) => {
    if (!o || !o.parent) return;
    if (!rest.has(o)) rest.set(o, o.position.clone());
    o.position.copy(rest.get(o)!);
    if (down) {
      o.parent.updateWorldMatrix(true, false);
      const w = o.parent.localToWorld(o.position.clone()).addScaledVector(fwdW, -PRESS_DEPTH);
      o.position.copy(o.parent.worldToLocal(w));
    }
    o.updateMatrixWorld(true); wake();
  };
  const wake = () => opts.wake(300);

  // Hold switch: the slider covers the orange mark when hold is off; hold on slides it away from the mark.
  let holdRest: THREE.Vector3 | null = null, holdTravel = 0;
  if (hold && holdMark) {
    const hb = new THREE.Box3().setFromObject(hold), mb = new THREE.Box3().setFromObject(holdMark);
    const toMark = mb.getCenter(new THREE.Vector3()).sub(hb.getCenter(new THREE.Vector3())).dot(rightW);
    holdTravel = Math.sign(toMark || 1) * (mb.getSize(new THREE.Vector3()).dot(new THREE.Vector3(Math.abs(rightW.x), Math.abs(rightW.y), Math.abs(rightW.z))));
    holdRest = hold.position.clone();
  }
  // Model rests with the orange showing (hold on); start with hold off: slider over the mark.
  // t: 0 = hold on (slider away from the mark), 1 = hold off (slider over it); a drag sets it freely, release snaps.
  let holdT = 1;
  const placeHold = (t: number) => {
    holdT = t;
    if (!hold || !holdRest || !hold.parent) return;
    hold.position.copy(holdRest);
    hold.parent.updateWorldMatrix(true, false);
    const w = hold.parent.localToWorld(hold.position.clone()).addScaledVector(rightW, holdTravel * t);
    hold.position.copy(hold.parent.worldToLocal(w));
    hold.updateMatrixWorld(true); wake();
  };
  const setHold = (on: boolean, silent = false) => {
    const changed = on !== holdOn;
    holdOn = on;
    placeHold(on ? 0 : 1);
    if (changed && !silent) click();
    draw(); wake();
  };
  // Where along the switch's travel the pointer is (metres along rightW), from a ray against the plane holding the
  // switch that faces up (the iPod's top edge).
  const holdPlane = new THREE.Plane().setFromNormalAndCoplanarPoint(upW, new THREE.Box3().setFromObject(hold ?? model).getCenter(new THREE.Vector3()));
  const holdCenterW = new THREE.Box3().setFromObject(hold ?? model).getCenter(new THREE.Vector3());
  const holdAxisAt = (e: PointerEvent): number | null => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = new THREE.Vector3();
    return ray.ray.intersectPlane(holdPlane, hit) ? hit.sub(holdCenterW).dot(rightW) : null;
  };

  let down: { id: string; x: number; y: number; pointer: number; last?: number; acc: number; holdFrom?: number; holdT0?: number; dragged?: boolean } | null = null;
  const onDown = (e: PointerEvent) => {
    if (e.button !== 0) return;
    const id = pick(e);
    if (!id) return;
    e.stopImmediatePropagation(); e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic pointer */ }
    down = { id, x: e.clientX, y: e.clientY, pointer: e.pointerId, acc: 0, last: id === 'wheel' ? angleAt(e) ?? undefined : undefined };
    if (id === 'hold') { down.holdFrom = holdAxisAt(e) ?? undefined; down.holdT0 = holdT; }
    if (id !== 'wheel' && id !== 'hold') sink((buttons as Record<string, THREE.Object3D | undefined>)[id], true);
    touch();
  };
  const onMove = (e: PointerEvent) => {
    if (!down) { if (!e.buttons) canvas.style.cursor = pick(e) ? 'pointer' : ''; return; }
    if (down.id === 'hold') {
      e.stopImmediatePropagation();
      const a = holdAxisAt(e);
      if (a === null || down.holdFrom === undefined || !holdTravel) return;
      if (down.dragged || Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_MAX_MOVE) {
        down.dragged = true;
        placeHold(Math.min(1, Math.max(0, down.holdT0! + (a - down.holdFrom) / holdTravel)));
      }
      return;
    }
    if (down.id !== 'wheel') return;
    e.stopImmediatePropagation();
    const a = angleAt(e);
    if (a === null) return;
    if (down.last !== undefined) {
      let d = a - down.last;
      if (d > Math.PI) d -= 2 * Math.PI; else if (d < -Math.PI) d += 2 * Math.PI;
      turnWheel(wheelAngle + d);
      if (!holdOn) {
        down.acc += d; touch();
        while (down.acc <= -WHEEL_STEP) { down.acc += WHEEL_STEP; scroll(1); }     // clockwise = down the list
        while (down.acc >= WHEEL_STEP) { down.acc -= WHEEL_STEP; scroll(-1); }
      }
      wake();
    }
    down.last = a;
  };
  const onUp = (e: PointerEvent) => {
    const d = down; down = null;
    if (!d) return;
    try { canvas.releasePointerCapture(d.pointer); } catch { /* ended */ }
    if (d.id !== 'wheel' && d.id !== 'hold') sink((buttons as Record<string, THREE.Object3D | undefined>)[d.id], false);
    if (d.id === 'hold' && d.dragged) { const on = holdT < 0.5; holdOn = !on; setHold(on); return; }   // snap to the nearer end
    const clicked = e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE;
    if (!clicked) return;
    if (d.id === 'hold') setHold(!holdOn);
    else if (d.id !== 'wheel') press(d.id as 'menu');
  };
  canvas.addEventListener('pointerdown', onDown, { capture: true, signal });
  canvas.addEventListener('pointermove', onMove, { capture: true, signal });
  window.addEventListener('pointerup', onUp, { signal });
  window.addEventListener('pointercancel', onUp, { signal });

  // ---------------------------------------------------------------- timers
  const timer = window.setInterval(() => {
    scheduleAhead();
    if (playing) {
      const s = SONGS[songIndex];
      if (nowPos() >= songLength(s) + 0.3) {
        if (repeat === 1) startSong(songIndex);
        else if (shuffle) startSong(Math.floor(Math.random() * SONGS.length));
        else if (songIndex + 1 < SONGS.length || repeat === 2) startSong(songIndex + 1);
        else { pause(); songPos = 0; }
      }
    }
    const want = blSecs() > 0 && (performance.now() < backlightUntil || !!down || playing);
    if (want !== lit) { setLit(want); wake(); }
    if (page.kind === 'now' || page.kind === 'clock') draw();
  }, 500);

  setHold(false, true);
  draw();

  return {
    dispose() {
      ac.abort(); clearInterval(timer);
      pause(); void ctx?.close();
      wheelPivot.parent?.attach(wheel);
      turnWheel(0);
      screen.material = oldMat; lcd.dispose(); tex.dispose();
      canvas.style.cursor = '';
    },
  };
}
