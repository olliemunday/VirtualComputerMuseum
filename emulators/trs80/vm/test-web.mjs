// Node smoke test of the TRS-80 Model I worker module (build/trs80.js) with a stub `workerApi`, as the host would drive it.
// The Level II ROM is read, for this local test only, from the upstream clone (external-sources/trs80/packages/trs80-emulator/
// roms/model1-level2.rom: Tandy's, not redistributable, never copied); set TRS80_ROM to use your own file. It boots to
// MEMORY SIZE? and READY, types a line (Shift handling: + needs it, digits must not), loads a program from a made-up tape (.cas
// played as audio, CLOAD, RUN), checks the picture and sound, and writes the last frame as a PPM. Files go to $TRS80_TEST_OUT
// (default: the OS temp folder).
//   node test-web.mjs        (build-trs80-web.sh test runs it after bundling)
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";
import assert from "node:assert/strict";
import { TRS80_KEY_CODES } from "../../../3d-web/src/vm/pc-keys.ts";

const here = dirname(fileURLToPath(import.meta.url));
const romPath = process.env.TRS80_ROM ?? resolve(here, "../../../external-sources/trs80/packages/trs80-emulator/roms/model1-level2.rom");
const outDir = process.env.TRS80_TEST_OUT ?? tmpdir();
mkdirSync(outDir, { recursive: true });

const { default: createModule } = await import(join(here, "build/trs80.js"));
const WIDTH = 384, HEIGHT = 192;
const Input = { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7 };
class Stop extends Error {}

/**
 * A stub host around one run of the module. `steps` is a list of { run(t), until(t), max } run one after another on the
 * module's frames: `run` once when the step starts (it may press keys), then the step ends when `until` is true (or after
 * `max` frames, which fails the test).
 */
function makeTrs80({ args = [], files = {}, steps }) {
    const module = { arguments: ["--turbo", ...args], preRun: [] };
    module.preRun.push(() => {
        for (const [name, data] of Object.entries(files)) {
            const slash = name.lastIndexOf("/");
            module.FS.mkdirTree(`/${name.slice(0, slash)}`);
            module.FS.createDataFile(`/${name.slice(0, slash)}`, name.slice(slash + 1), new Uint8Array(data), true, true, true);
        }
    });
    const keys = [];
    const t = { errors: [], blits: 0, frame: null, video: null, audio: null, audioBytes: 0, audioPeak: 0, speed: [], floppy: [], frames: 0 };
    let step = 0, stepFrames = 0, started = false;
    const api = {
        InputBufferAddresses: Input,
        didOpenVideo: (w, h) => (t.video = { w, h }),
        didOpenAudio: (rate, bits, channels) => (t.audio = { rate, bits, channels }),
        blit(ptr, size) {
            t.blits++;
            t.frame = module.HEAPU8.slice(ptr, ptr + size);
            if (step >= steps.length) throw new Stop();
            if (!started) { started = true; steps[step].run?.(t); }
            stepFrames++;
            if (steps[step].until?.(t) ?? stepFrames > (steps[step].frames ?? 1)) {
                step++; stepFrames = 0; started = false;
            } else if (stepFrames > (steps[step].max ?? 600)) {
                throw new Error(`step ${step} (${steps[step].name}) did not finish; screen:\n${screenText(module.trs80.screen)}`);
            }
        },
        audioBufferSize: () => 0,
        enqueueAudio(ptr, size) {
            t.audioBytes += size;
            for (const v of new Float32Array(module.HEAPU8.slice(ptr, ptr + size).buffer)) t.audioPeak = Math.max(t.audioPeak, Math.abs(v));
        },
        acquireInputLock: () => (keys.length ? 1 : 0),
        getInputValue(addr) {
            if (addr === Input.keyEventFlagAddr) return keys.length ? 1 : 0;
            if (addr === Input.keyCodeAddr) return keys[0].code;
            if (addr === Input.keyStateAddr) return keys[0].down ? 1 : 0;
            return 0;
        },
        releaseInputLock: () => keys.shift(),
        consumeReset: () => 0,
        floppyStatus: (s) => t.floppy.push(s),
        reportSpeed: (p) => t.speed.push(p),
        reportError: (e) => t.errors.push(e),
        sleep() {},
    };
    const down = (name) => keys.push({ code: TRS80_KEY_CODES[name], down: true });
    const up = (name) => keys.push({ code: TRS80_KEY_CODES[name], down: false });
    // By the character a US PC keyboard prints.
    const shifted = { "+": "Equal", '"': "Quote", "*": "Digit8", ":": "Semicolon", "(": "Digit9", ")": "Digit0", "=": "Equal" };
    const plain = { " ": "Space", ".": "Period", ",": "Comma", "-": "Minus", "/": "Slash", ";": "Semicolon", "=": "Equal" };
    Object.assign(t, {
        press(name) { down(name); up(name); },
        type(text) {
            for (const ch of text) {
                if (ch === "\n") t.press("Enter");
                else if (ch in plain && ch !== "=" && ch !== "+") t.press(plain[ch]);
                else if (ch in shifted) { down("ShiftLeft"); t.press(shifted[ch]); up("ShiftLeft"); }
                else if (/[A-Z]/.test(ch)) t.press(`Key${ch}`);
                else if (/[0-9]/.test(ch)) t.press(`Digit${ch}`);
                else throw new Error(`no key for ${JSON.stringify(ch)}`);
            }
        },
        keys, down, up, module,
        async run() {
            globalThis.workerApi = api;
            const t0 = performance.now();
            try {
                await createModule(module);
            } catch (e) {
                if (!(e instanceof Stop)) throw e;
            }
            t.seconds = (performance.now() - t0) / 1000;
            return t;
        },
    });
    return t;
}

/** The 64 x 16 video RAM as text (semigraphics shown as #). */
function screenText(screen) {
    const rows = [];
    for (let y = 0; y < 16; y++) {
        let row = "";
        for (let x = 0; x < 64; x++) {
            let c = screen.ram[y * 64 + x];
            if (c < 0x20) c += 0x40;   // Level II keeps the capitals in 0x00..0x1F (the CG chip's bank 1): upstream's model1ScreenCodeToModel3
            row += c >= 0x80 ? "#" : c >= 0x20 ? String.fromCharCode(c) : " ";
        }
        rows.push(row.trimEnd());
    }
    return rows.join("\n").replace(/\n+$/, "");
}

function writePpm(name, frame) {
    const rgb = Buffer.alloc(WIDTH * HEIGHT * 3);
    for (let i = 0; i < WIDTH * HEIGHT; i++) {
        rgb[i * 3] = frame[i * 4];
        rgb[i * 3 + 1] = frame[i * 4 + 1];
        rgb[i * 3 + 2] = frame[i * 4 + 2];
    }
    writeFileSync(join(outDir, name), Buffer.concat([Buffer.from(`P6\n${WIDTH} ${HEIGHT}\n255\n`), rgb]));
    return join(outDir, name);
}

/** A tape of one tokenized BASIC program, as CSAVE writes it: D3 D3 D3, the name, the program as it sits in memory (from 0x42E9), 00 00 00. */
function basicTape() {
    // 10 PRINT 7*6: line number, PRINT token (0xB2), the text (0xCF is the * token), end of line; the link at its front points past it
    const body = [0x0a, 0x00, 0xb2, 0x20, 0x37, 0xcf, 0x36, 0x00];
    const link = 0x42e9 + 2 + body.length;
    const program = [link & 0xff, link >> 8, ...body, 0x00, 0x00];
    return Uint8Array.from([0xd3, 0xd3, 0xd3, 0x41, ...program, 0x00, 0x00, 0x00]);
}

const rom = readFileSync(romPath);
const contains = (screen, text) => screenText(screen).includes(text);
const results = [];
const report = (name, ok, detail = "") => { results.push(ok); console.log(`${ok ? "ok  " : "FAIL"} ${name}${detail ? `: ${detail}` : ""}`); };

// 1. Boot, MEMORY SIZE?, READY, a line of BASIC.
{
    const trs = makeTrs80({
        files: { "roms/level2.rom": rom },
        steps: [
            { name: "memory size", until: (t) => contains(t.module.trs80.screen, "MEMORY SIZE?"), max: 400 },
            { name: "enter", run: (t) => t.press("Enter"), until: (t) => contains(t.module.trs80.screen, "READY"), max: 400 },
            { name: "print", run: (t) => t.type("PRINT 2+2\n"), until: (t) => /^ 4$/m.test(screenText(t.module.trs80.screen)), max: 900 },
            { name: "shifted symbols", run: (t) => t.type('PRINT "A"+"B";(3-1)*2\n'), until: (t) => /^AB 4$/m.test(screenText(t.module.trs80.screen)), max: 1500 },
            { name: "settle", frames: 60 },
        ],
    });
    await trs.run();
    const text = screenText(trs.module.trs80.screen);
    console.log(text.replace(/^/gm, "  | "));
    report("boots to MEMORY SIZE? and READY", /RADIO SHACK LEVEL II BASIC/.test(text) && /READY/.test(text));
    report("PRINT 2+2 gives 4 (digits type without Shift, + with it)", /^ 4$/m.test(text));
    report('string and symbol keys ("A"+"B";(3-1)*2)', /^AB 4$/m.test(text));
    report("video opened 384 x 192, frames blitted", trs.video?.w === WIDTH && trs.video?.h === HEIGHT && trs.blits > 100, JSON.stringify(trs.video));
    const lit = [...trs.frame.filter((_, i) => i % 4 === 0)].filter((v) => v === 255).length;
    report("frame has white pixels on black", lit > 500 && lit < WIDTH * HEIGHT / 2, `${lit} white`);
    report("audio opened 48 kHz mono float32", trs.audio?.rate === 48000 && trs.audio?.channels === 1);
    report("no errors", trs.errors.length === 0, trs.errors.join("; "));
    console.log(`  ppm: ${writePpm("trs80-boot.ppm", trs.frame)} (${trs.seconds.toFixed(1)} s)`);
}

// 2. A tape: .cas played as audio, CLOAD, RUN.
{
    const trs = makeTrs80({
        files: { "roms/level2.rom": rom, "tapes/tape.cas": basicTape() },
        steps: [
            { name: "memory size", until: (t) => contains(t.module.trs80.screen, "MEMORY SIZE?"), max: 400 },
            { name: "enter", run: (t) => t.press("Enter"), until: (t) => contains(t.module.trs80.screen, "READY"), max: 400 },
            { name: "cload", run: (t) => t.type("CLOAD\n"), frames: 1 },
            { name: "loading", until: (t) => t.module.trs80.tape.position > 0 && !t.module.trs80.tape.motor, max: 20000 },
            { name: "run", run: (t) => t.type("RUN\n"), until: (t) => /^ 42$/m.test(screenText(t.module.trs80.screen)), max: 1500 },
        ],
    });
    await trs.run();
    const text = screenText(trs.module.trs80.screen);
    console.log(text.replace(/^/gm, "  | "));
    report("CLOAD from a .cas tape, then RUN prints 42", /^ 42$/m.test(text));
}

const failed = results.filter((ok) => !ok).length;
console.log(failed ? `${failed} FAILED` : "all ok");
process.exit(failed ? 1 : 0);
