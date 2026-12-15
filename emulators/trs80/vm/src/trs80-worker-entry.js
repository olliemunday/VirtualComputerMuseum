// The TRS-80 Model I module for 3d-web's emulator worker (src/vm/worker.ts). lkesteloot/trs80 (external-sources/trs80) is
// TypeScript with no wasm, so this file stands in for the Emscripten glue, as emulators/bbc/vm/src/bbc-worker-entry.js does.
// It follows the same contract: a default export createModule(module) that exposes module.HEAPU8 and module.FS (worker.ts
// puts the page's files in it from module.preRun), calls module.onRuntimeInitialized, and then runs the machine's main loop
// forever, sleeping in workerApi.sleep, using the global `workerApi` the worker defines.
//
// What is used of the upstream: Trs80 (the Z80 board: memory map, video RAM, keyboard matrix at 0x3800, the 40 Hz timer
// interrupt, the cassette port, the Expansion Interface's floppy controller) with its Keyboard, FloppyDiskController and
// CassettePlayer/SoundPlayer hooks; trs80-base's file decoders (floppy images) and fonts. Not used: trs80-emulator-web (the
// DOM screen, its own tick loop on requestAnimationFrame) and the ROMs upstream embeds: the Level II ROM is the user's
// (build-trs80-web.sh stubs the upstream ROM modules out), taken from the VM's files as roms/level2.rom.
import {
    BasicLevel, CassettePlayer, CGChip, Config, Keyboard, ModelType, RamSize, Trs80, Trs80Screen,
} from "trs80-emulator";
import { decodeTrs80File, isFloppy, MODEL1A_FONT, MODEL1B_FONT, TRS80_SCREEN_BEGIN, TRS80_SCREEN_END } from "trs80-base";
import { TRS80_KEY_CODES } from "../../../../3d-web/src/vm/pc-keys.ts";

// The Model I's picture: 64 x 16 characters of 6 x 12 dots (the 5 x 7 CG glyph in a 6 x 12 cell, semigraphics 2 x 3 blocks
// of 3 x 4 dots), 384 x 192 dots. The tube shows it 4:3, so the page stretches it (the dots are not square).
const CHAR_W = 6, CHAR_H = 12, COLS = 64, ROWS = 16;
export const WIDTH = COLS * CHAR_W, HEIGHT = ROWS * CHAR_H;
const SAMPLE_RATE = 48000;
const FPS = 60;
const FRAME_SECONDS = 1 / FPS;
const TURBO_SLICES = 6;   // while the cassette motor runs the CPU runs this many slices per frame (a 4 KB tape is a minute at 500 baud)

// The "heap" the worker reads pixels and sound from (worker.ts blit/enqueueAudio take pointers into module.HEAPU8).
// Never zero: blit() ignores a null pointer.
const AUDIO_PTR = 0x1000, AUDIO_MAX = 0xf000;
const FRAME_PTR = 0x10000, FRAME_BYTES = WIDTH * HEIGHT * 4;
const HEAP_BYTES = 0x100000;

function parseArgs(args) {
    const options = { cg: "lower", ram: 48, turbo: false };
    for (let i = 0; i < args.length; i++) {
        const arg = args[i];
        if (arg === "--cg") options.cg = args[++i];            // "lower" (the lower case kit's chip, default) or "original" (the stock chip)
        else if (arg === "--ram") options.ram = Number(args[++i]);   // 4, 16, 32 or 48 (KB)
        else if (arg === "--turbo") options.turbo = true;      // no pacing: as fast as the host allows
    }
    return options;
}

/** A small in-memory file system: what worker.ts's preRun hook writes the page's files into. */
function makeFs() {
    const files = new Map();
    return {
        files,
        mkdirTree() {},
        createDataFile(parent, name, data) {
            files.set(`${parent === "/" ? "" : parent}/${name}`.replace(/^\/+/, ""), data);
        },
        readdir: () => [],
    };
}

// --- screen ---------------------------------------------------------------------------------------------------
/** The video RAM (1 KB at 0x3C00) drawn into 384 x 192 white-on-black RGBA, with the glyphs of the chosen CG chip. */
class FrameScreen extends Trs80Screen {
    constructor(cgLower) {
        super();
        this.ram = new Uint8Array(COLS * ROWS).fill(32);
        this.dirty = true;
        // Font.makeFontSheet() is the upstream's own glyph layout: 24 lines per character (each of the 12 doubled), 256 characters
        // across, 6 dots per character; every second line is the 12-line glyph. Characters 128..255 are the 2 x 3 blocks.
        const sheet = (cgLower ? MODEL1B_FONT : MODEL1A_FONT).makeFontSheet();
        this.glyphs = new Uint8Array(256 * CHAR_H * CHAR_W);
        for (let ch = 0; ch < 256; ch++) {
            for (let y = 0; y < CHAR_H; y++) {
                for (let x = 0; x < CHAR_W; x++) this.glyphs[(ch * CHAR_H + y) * CHAR_W + x] = sheet[((y * 2) * 256 + ch) * CHAR_W + x] ? 255 : 0;
            }
        }
    }
    /** The Trs80 constructor calls this; the Model I has nothing to configure here. */
    setConfig() {}
    writeChar(address, value) {
        const offset = address - TRS80_SCREEN_BEGIN;
        if (this.ram[offset] !== value) {
            this.ram[offset] = value;
            this.dirty = true;
        }
    }
    setExpandedCharacters(expanded) {
        if (expanded !== this.isExpandedCharacters()) {
            super.setExpandedCharacters(expanded);
            this.dirty = true;
        }
    }
    /** Draws into `heap` at FRAME_PTR. In 32-column mode (port 0xFF bit 3) each dot is doubled and only the even memory columns show, as upstream's shader does. */
    render(heap) {
        const expanded = this.isExpandedCharacters();
        const out = new Uint32Array(heap.buffer, heap.byteOffset + FRAME_PTR, WIDTH * HEIGHT);
        for (let row = 0; row < ROWS; row++) {
            for (let px = 0; px < WIDTH; px++) {
                const cell = expanded ? px >> 1 : px;
                const col = Math.floor(cell / CHAR_W);
                const ch = this.ram[row * COLS + (expanded ? col * 2 : col)];
                const gx = cell % CHAR_W;
                for (let y = 0; y < CHAR_H; y++) {
                    out[(row * CHAR_H + y) * WIDTH + px] = this.glyphs[(ch * CHAR_H + y) * CHAR_W + gx] ? 0xffffffff : 0xff000000;
                }
            }
        }
        this.dirty = false;
    }
}

// --- sound ----------------------------------------------------------------------------------------------------
/**
 * The cassette-port output (what the Model I's speaker leads to: CSAVE's tones, and the clicks of anything that writes the
 * port) arrives as (t-state, level) changes. Each frame they are sample-and-held to 48 kHz mono, with a DC blocker.
 */
class SoundOut {
    constructor() {
        this.events = [];
        this.floppyMotor = false;
        this.time = 0;     // t-state of the next output sample
        this.level = 0;
        this.px = 0;
        this.py = 0;
    }
    setAudioValue(left, right, tStateCount, clockHz) {
        this.clockHz = clockHz;
        this.events.push(tStateCount, (left + right) / 2);
    }
    setFloppyMotorOn(on) { this.floppyMotor = on; }
    trackMoved() {}
    /** Samples up to t-state `now` as a Float32Array (or null). */
    collect(now, clockHz) {
        const ratio = clockHz / SAMPLE_RATE;
        const count = Math.min(Math.floor((now - this.time) / ratio), AUDIO_MAX / 4);
        if (count <= 0) return null;
        const out = new Float32Array(count);
        const events = this.events;
        let next = 0;
        for (let i = 0; i < count; i++) {
            const t = this.time + i * ratio;
            while (next < events.length && events[next] <= t) this.level = events[next + 1], next += 2;
            const x = this.level * 0.25;
            const y = x - this.px + 0.995 * this.py;
            this.px = x;
            this.py = y;
            out[i] = y;
        }
        this.time += count * ratio;
        events.splice(0, next);
        return out;
    }
    /** Drops what is pending (the machine ran faster than real time). */
    skipTo(now) {
        this.events.length = 0;
        this.time = now;
    }
}

// --- cassette -------------------------------------------------------------------------------------------------
/**
 * A tape the Model I reads through port 0xFF. `.cas` is the raw 500 baud (Level II) byte stream: it is played as audio the way
 * trs80-cassette's LowSpeedTapeEncoder makes it (per bit a clock pulse, then a data pulse for a 1; 2 ms a bit), with the
 * leader and 0xA5 sync byte put in front if the file has none. `.wav` (PCM, 8 or 16 bit) is played as it is. The position
 * moves only while the motor runs, so several programs on one tape load one after the other.
 */
class Tape extends CassettePlayer {
    constructor(samples, rate) {
        super();
        this.samples = samples;
        this.samplesPerSecond = rate;
        this.position = 0;
        this.motor = false;
    }
    onMotorStart() { this.motor = true; }
    onMotorStop() { this.motor = false; }
    readSample() {
        return this.position < this.samples.length ? this.samples[this.position++] : 0;
    }
    static fromCas(bytes, rate = 44100) {
        let data = bytes;
        if (!(bytes[0] === 0x00 || bytes[0] === 0xa5 || bytes[0] === 0x55)) {
            data = new Uint8Array(255 + 1 + bytes.length);
            data[255] = 0xa5;
            data.set(bytes, 256);
        }
        const cycleLength = Math.round(rate / 500 / 2);
        const pulse = new Float32Array(cycleLength);
        const offset = Math.round(cycleLength / 4);
        for (let i = 0; i < cycleLength / 2; i++) pulse[i + offset] = Math.sin((2 * Math.PI * i) / (cycleLength / 2)) * 0.5;
        const lead = Math.round(rate / 2);
        const samples = new Float32Array(lead + data.length * 8 * 2 * cycleLength + lead);
        let at = lead;
        for (const byte of data) {
            for (let bit = 7; bit >= 0; bit--) {
                samples.set(pulse, at);
                at += cycleLength;
                if (byte & (1 << bit)) samples.set(pulse, at);
                at += cycleLength;
            }
        }
        return new Tape(samples, rate);
    }
    static fromWav(bytes) {
        const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        if (bytes.length < 44 || view.getUint32(0) !== 0x52494646 || view.getUint32(8) !== 0x57415645) return null;   // RIFF....WAVE
        let channels = 1, rate = 44100, bits = 16, data = null;
        for (let at = 12; at + 8 <= bytes.length;) {
            const id = view.getUint32(at), size = view.getUint32(at + 4, true);
            if (id === 0x666d7420) {   // "fmt "
                channels = view.getUint16(at + 10, true);
                rate = view.getUint32(at + 12, true);
                bits = view.getUint16(at + 22, true);
            } else if (id === 0x64617461) {   // "data"
                data = at + 8;
                const end = Math.min(bytes.length, data + size);
                const step = (bits / 8) * channels;
                const samples = new Float32Array(Math.floor((end - data) / step));
                for (let i = 0; i < samples.length; i++) {
                    const p = data + i * step;
                    samples[i] = bits === 8 ? (bytes[p] - 128) / 128 : view.getInt16(p, true) / 32768;
                }
                return new Tape(samples, rate);
            }
            at += 8 + size + (size & 1);
        }
        return null;
    }
}

// --- keyboard -------------------------------------------------------------------------------------------------
// The host sends positions (KeyboardEvent.code); the upstream Keyboard takes the character a key types, and forces Shift up
// or down to suit it (the Model III's layout), so a Shift key sent on its own would be undone by the next digit. Characters
// therefore come from a US PC keyboard, [unshifted, shifted], as the BBC port does, and the TRS-80's own keys by name:
// Escape (the Keyboard's name for BREAK), "\\" (CLEAR), "Enter", arrows, "Backspace" (also the left arrow). A PC Shift+6 (^)
// is the up arrow, which types the Level II's exponent sign; Shift+2 is @, Shift+' is ".
// An entry is one key string for both Shift states, or [unshifted, shifted].
const pair = (two) => [two[0], two[1]];
const US_CHARACTERS = {
    Digit1: pair("1!"), Digit2: pair("2@"), Digit3: pair("3#"), Digit4: pair("4$"), Digit5: pair("5%"), Digit6: ["6", "ArrowUp"],
    Digit7: pair("7&"), Digit8: pair("8*"), Digit9: pair("9("), Digit0: pair("0)"), Minus: pair("-_"), Equal: pair("=+"),
    Semicolon: pair(";:"), Quote: ["'", '"'], Comma: pair(",<"), Period: pair(".>"), Slash: pair("/?"), Backquote: "`",
    IntlRo: ":", IntlYen: "@",   // the model's own colon and @ keys (desk-keyboard.ts TRS80_KEY_NAMES)
    Backslash: "\\", Home: "\\", Delete: "\\",   // CLEAR
    Space: " ", Enter: "Enter", NumpadEnter: "Enter", Backspace: "Backspace",
    ArrowUp: "ArrowUp", ArrowDown: "ArrowDown", ArrowLeft: "ArrowLeft", ArrowRight: "ArrowRight",
    Escape: "Escape", Pause: "Escape", F12: "Escape",   // BREAK
    NumpadDecimal: ".", NumpadAdd: "+", NumpadSubtract: "-", NumpadMultiply: "*", NumpadDivide: "/",
};
for (const letter of "ABCDEFGHIJKLMNOPQRSTUVWXYZ") US_CHARACTERS[`Key${letter}`] = [letter.toLowerCase(), letter];
for (let digit = 0; digit < 10; digit++) US_CHARACTERS[`Numpad${digit}`] = String(digit);
const SHIFT_KEYS = new Set(["ShiftLeft", "ShiftRight"]);

function invert(table) {
    const out = new Map();
    for (const [name, number] of Object.entries(table)) if (!out.has(number)) out.set(number, name);
    return out;
}

/** Host key event -> upstream Keyboard.keyEvent(). */
function makeKeyboard(keyboard) {
    const table = invert(TRS80_KEY_CODES);
    const shifts = new Set();
    const pressed = new Map();   // host key name -> the key string it was pressed as
    return function key(code, down) {
        const name = table.get(code);
        if (!name) return;
        if (SHIFT_KEYS.has(name)) {
            const before = shifts.size > 0;
            if (down) shifts.add(name); else shifts.delete(name);
            if (before !== shifts.size > 0) keyboard.keyEvent("Shift", shifts.size > 0);
            return;
        }
        if (!down) {
            const as = pressed.get(name);
            if (as !== undefined) keyboard.keyEvent(as, false);
            pressed.delete(name);
            return;
        }
        const entry = US_CHARACTERS[name];
        if (entry === undefined) return;
        const as = Array.isArray(entry) ? entry[shifts.size > 0 ? 1 : 0] : entry;
        if (pressed.has(name)) return;   // auto-repeat: the key is still down
        pressed.set(name, as);
        keyboard.keyEvent(as, true);
    };
}

// --- the machine ----------------------------------------------------------------------------------------------
function latin1(bytes) {
    let out = "";
    for (let i = 0; i < bytes.length; i += 0x2000) out += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x2000));
    return out;
}

const ROM_FILE = "roms/level2.rom";
const DISK_NAMES = [0, 1].map((drive) => ["dsk", "jv1", "jv3", "dmk"].map((ext) => `disks/drive${drive}.${ext}`));

export default async function createModule(module) {
    const fs = makeFs();
    module.FS = fs;
    const heap = new Uint8Array(HEAP_BYTES);
    Object.defineProperty(module, "HEAPU8", { get: () => heap });
    for (const hook of module.preRun ?? []) hook();

    const api = globalThis.workerApi;
    const options = parseArgs(module.arguments ?? []);
    const rom = fs.files.get(ROM_FILE);
    if (!rom) {
        // The page leaves out an optional file that is not on the server (404); say which one, and stay idle.
        api.reportError(
            "TRS-80 Level II ROM not found. Put the Model I Level II ROM image (12288 bytes) in " +
                "3d-web/vms/trs-80/files/level2.rom (see emulators/trs80/vm/README.md).",
        );
        return;
    }
    if (rom.length !== 0x3000) api.reportError(`TRS-80: level2.rom is ${rom.length} bytes, a Model I Level II ROM is 12288`);

    const ram = { 4: RamSize.RAM_4_KB, 16: RamSize.RAM_16_KB, 32: RamSize.RAM_32_KB, 48: RamSize.RAM_48_KB }[options.ram] ?? RamSize.RAM_48_KB;
    const config = Config.makeDefault().edit()
        .withModelType(ModelType.MODEL1)
        .withBasicLevel(BasicLevel.LEVEL2)
        .withCGChip(options.cg === "original" ? CGChip.ORIGINAL : CGChip.LOWER_CASE)
        .withRamSize(ram)
        .withCustomRom(latin1(rom))
        .build();

    const screen = new FrameScreen(config.cgChip === CGChip.LOWER_CASE);
    const keyboard = new Keyboard();
    const sound = new SoundOut();

    // A tape, if the page has one (tapes/tape.cas or tapes/tape.wav); the user types CLOAD or SYSTEM.
    const casFile = fs.files.get("tapes/tape.cas"), wavFile = fs.files.get("tapes/tape.wav");
    let tape = (wavFile && Tape.fromWav(new Uint8Array(wavFile))) || (casFile && Tape.fromCas(new Uint8Array(casFile))) || null;
    if (!tape && (wavFile || casFile)) api.reportError("TRS-80: could not read the tape file");
    tape ??= new Tape(new Float32Array(0), 44100);

    const trs80 = new Trs80(config, screen, keyboard, tape, sound);
    keyboard.emulatorStarted = true;

    // Floppy images (disks/drive0.dsk|jv1|jv3|dmk, drive1...): the format is read from the name and the contents. They are
    // not written back to the page: changes last until the machine is switched off.
    const drives = [];
    for (let drive = 0; drive < 2; drive++) {
        const name = DISK_NAMES[drive].find((n) => fs.files.has(n));
        if (!name) continue;
        const decoded = decodeTrs80File(new Uint8Array(fs.files.get(name)), { filename: name });
        if (isFloppy(decoded)) {
            trs80.loadFloppyDisk(decoded, drive);
            drives[drive] = true;
        } else {
            api.reportError(`TRS-80: ${name} is not a floppy image`);
        }
    }
    trs80.reset();   // with a disk in drive 0 the ROM boots it

    module.trs80 = { trs80, screen, keyboard, tape, sound };   // for the Node tests
    module.onRuntimeInitialized?.();
    run(trs80, keyboard, screen, sound, tape, drives, api, options, heap);
}

function run(trs80, keyboard, screen, sound, tape, drives, api, options, heap) {
    const addr = api.InputBufferAddresses;
    api.didOpenVideo(WIDTH, HEIGHT);
    api.didOpenAudio(SAMPLE_RATE, 32, 1);
    const key = makeKeyboard(keyboard);
    const clockHz = trs80.clockHz;
    const slice = Math.round(clockHz / FPS);

    // The page hands over one key event per lock: take it whenever the lock is ours.
    const pollInput = () => {
        if (!api.acquireInputLock()) return;
        if (api.getInputValue(addr.keyEventFlagAddr)) key(api.getInputValue(addr.keyCodeAddr), api.getInputValue(addr.keyStateAddr) === 1);
        api.releaseInputLock();
    };
    // Drive i: bit 2i the motor (the LED), bit 2i+1 a disc in. The Model I's motors run all together.
    let floppyStatus = -1;
    const reportFloppies = () => {
        let status = 0;
        for (let i = 0; i < 2; i++) status |= ((sound.floppyMotor && drives[i] ? 1 : 0) << (i * 2)) | ((drives[i] ? 1 : 0) << (i * 2 + 1));
        if (status !== floppyStatus) { floppyStatus = status; api.floppyStatus?.(status); }
    };

    let deadline = performance.now();
    let statStart = deadline, statTStates = 0, frames = 0, shown = false;
    sound.skipTo(trs80.tStateCount);
    for (;;) {
        pollInput();
        if (api.consumeReset?.()) trs80.reset();
        const start = trs80.tStateCount;
        const turbo = tape.motor && !options.turbo;
        const slices = turbo ? TURBO_SLICES : 1;
        try {
            const target = start + slice * slices;
            while (trs80.tStateCount < target) {
                trs80.step();
            }
        } catch (error) {
            api.reportError(`TRS-80 stopped: ${error instanceof Error ? error.message : error}`);
            return;
        }
        frames++;
        if (screen.dirty || !shown || frames % 15 === 0) {
            screen.render(heap);
            api.blit(FRAME_PTR, FRAME_BYTES);
            shown = true;
        }
        if (turbo) sound.skipTo(trs80.tStateCount);
        else {
            const samples = sound.collect(trs80.tStateCount, clockHz);
            // Drop a block rather than let the page's buffer fall more than 0.25 s behind.
            if (samples && api.audioBufferSize() < SAMPLE_RATE) {
                new Float32Array(heap.buffer, AUDIO_PTR, samples.length).set(samples);   // little-endian float32, mono
                api.enqueueAudio(AUDIO_PTR, samples.length * 4);
            }
        }
        reportFloppies();

        const now = performance.now();
        statTStates += trs80.tStateCount - start;
        if (now - statStart >= 1000) {
            api.reportSpeed?.(Math.round((statTStates / ((now - statStart) / 1000) / clockHz) * 100));
            statStart = now;
            statTStates = 0;
        }
        if (options.turbo) { deadline = now; continue; }
        deadline += FRAME_SECONDS * 1000;
        if (now - deadline > 100) deadline = now;   // far behind (paused, tab hidden): don't catch up in a burst
        // sleep() returns early when the page has input waiting: take it, then sleep the rest.
        for (let left = deadline - performance.now(); left > 0.5; left = deadline - performance.now()) {
            api.sleep(left / 1000);
            pollInput();
        }
    }
}
