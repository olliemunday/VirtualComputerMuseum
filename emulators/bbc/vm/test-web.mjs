// Node smoke test of the BBC Micro worker module (build/bbc.js) with a stub `workerApi`, as the host would drive it.
// The ROMs are read, for this local test only, from jsbeeb's own public/roms (not redistributable, never copied);
// set BBC_ROMS to another folder with os.rom, BASIC.ROM and b/DFS-1.2.rom to use your own. Discs come from jsbeeb's
// public/discs. It boots to the BASIC prompt, types a line, catalogues a disc, checks sound and the write-back of
// a disc change, writes the last frame as a PPM and reports the emulated speed. Files go to $BBC_TEST_OUT
// (default: the OS temp folder).
//   node test-web.mjs        (build-bbc-web.sh test runs it after bundling)
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";
import assert from "node:assert/strict";
import { PC_KEY_CODES } from "../../../3d-web/src/vm/pc-keys.ts";
import { ADB_KEY_CODES } from "../../../3d-web/src/vm/adb-keys.ts";

const here = dirname(fileURLToPath(import.meta.url));
const jsbeeb = resolve(here, "../../../external-sources/jsbeeb");
const romDir = process.env.BBC_ROMS ?? join(jsbeeb, "public/roms");
const discDir = join(jsbeeb, "public/discs");
const outDir = process.env.BBC_TEST_OUT ?? tmpdir();
mkdirSync(outDir, { recursive: true });

const { default: createModule } = await import(join(here, "build/bbc.js"));
const WIDTH = 896, HEIGHT = 600;
const Input = { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7 };
class Stop extends Error {}

/**
 * A stub host around one run of the module. `onFrame(frame, bbc)` runs after each blit (frame 1, 2, ...) and may
 * call bbc.type(...), bbc.stop(). Runs flat out (--turbo): the stub's sleep() is never reached.
 */
function makeBbc({ args = [], withRoms = true, disks = {}, keyTable = PC_KEY_CODES, onFrame }) {
    const module = { arguments: ["--turbo", "--keys", keyTable === PC_KEY_CODES ? "pc" : "adb", ...args], preRun: [] };
    const files = {};
    if (withRoms) for (const name of ["os.rom", "BASIC.ROM", "b/DFS-1.2.rom"]) files[`roms/${name}`] = readFileSync(join(romDir, name));
    // As worker.ts does: the page's files go into module.FS from a preRun hook.
    module.preRun.push(() => {
        for (const [name, data] of Object.entries(files)) {
            const slash = name.lastIndexOf("/");
            module.FS.mkdirTree(`/${name.slice(0, slash)}`);
            module.FS.createDataFile(`/${name.slice(0, slash)}`, name.slice(slash + 1), new Uint8Array(data), true, true, true);
        }
    });
    const diskNames = Object.keys(disks);
    const open = [];
    const keys = [];
    const bbc = { errors: [], blits: 0, frame: null, video: null, audio: null, audioBytes: 0, audioPeak: 0, speed: [], floppy: [], diskWrites: 0 };
    const api = {
        InputBufferAddresses: Input,
        didOpenVideo: (w, h) => (bbc.video = { w, h }),
        didOpenAudio: (rate, bits, channels) => (bbc.audio = { rate, bits, channels }),
        blit(ptr, size) {
            bbc.blits++;
            bbc.frame = module.HEAPU8.slice(ptr, ptr + size);
            onFrame?.(bbc.blits, bbc);
        },
        audioBufferSize: () => 0,
        enqueueAudio(ptr, size) {
            bbc.audioBytes += size;
            for (const v of new Float32Array(module.HEAPU8.slice(ptr, ptr + size).buffer)) bbc.audioPeak = Math.max(bbc.audioPeak, Math.abs(v));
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
        consumeFloppyAction: () => 0,
        floppyStatus: (s) => bbc.floppy.push(s),
        reportSpeed: (p) => bbc.speed.push(p),
        reportError: (e) => bbc.errors.push(e),
        sleep() {},
        disks: {
            names: () => diskNames,
            open(name) {
                if (!(name in disks)) return -1;
                open.push(name);
                return open.length - 1;
            },
            close() {},
            size: (id) => disks[open[id]].length,
            read(id, ptr, offset, length) {
                module.HEAPU8.set(disks[open[id]].subarray(offset, offset + length), ptr);
                return length;
            },
            write(id, ptr, offset, length) {
                disks[open[id]].set(module.HEAPU8.subarray(ptr, ptr + length), offset);
                bbc.diskWrites++;
                return length;
            },
        },
    };
    const down = (name) => keys.push({ code: keyTable[name], down: true });
    const up = (name) => keys.push({ code: keyTable[name], down: false });
    // The natural layout is by character as a US PC keyboard prints it
    const shifted = { "*": ["Digit8"], "+": ["Equal"], '"': ["Quote"], ":": ["Semicolon"] };
    Object.defineProperty(bbc, "machine", { get: () => module.bbc });
    Object.assign(bbc, {
        press(name) { down(name); up(name); },
        type(text) {
            for (const ch of text) {
                if (ch === " ") bbc.press("Space");
                else if (ch === "\n") bbc.press("Enter");
                else if (ch === ".") bbc.press("Period");
                else if (ch === "$") { down("ShiftLeft"); bbc.press("Digit4"); up("ShiftLeft"); }
                else if (ch in shifted) { down("ShiftLeft"); bbc.press(shifted[ch][0]); up("ShiftLeft"); }
                else if (/[A-Z]/.test(ch)) bbc.press(`Key${ch}`);
                else if (/[0-9]/.test(ch)) bbc.press(`Digit${ch}`);
                else throw new Error(`no key for ${JSON.stringify(ch)}`);
            }
        },
        keys,
        down, up,
        stop() { throw new Stop(); },
        module,
        async run() {
            globalThis.workerApi = api;
            const t0 = performance.now();
            try {
                await createModule(module);
            } catch (e) {
                if (!(e instanceof Stop)) throw e;
            }
            bbc.seconds = (performance.now() - t0) / 1000;
            return bbc;
        },
    });
    return bbc;
}

/** MODE 7 screen memory, 40 x 25 at &7C00 (teletext control codes shown as spaces). */
function screenText(cpu) {
    const rows = [];
    for (let y = 0; y < 25; y++) {
        let row = "";
        for (let x = 0; x < 40; x++) {
            const c = cpu.readmem(0x7c00 + y * 40 + x) & 0x7f;
            row += c >= 0x20 ? String.fromCharCode(c) : " ";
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

const indent = (text) => text.replace(/^/gm, "  | ");
const section = (title) => console.log(`\n== ${title}`);

// ---- 0. the key tables carry the keys the BBC needs
section("key tables");
for (const [label, table] of [["pc", PC_KEY_CODES], ["adb", ADB_KEY_CODES]]) {
    for (const name of ["F1", "F10", "F12", "End", "Backquote", "CapsLock", "ArrowLeft", "Delete", "Tab", "Escape", "ShiftLeft", "ControlLeft", "Enter"]) {
        assert.ok(name in table, `${label} key table has ${name}`);
    }
}
console.log("pc and adb tables have f0 (F10), BREAK (F12), COPY (End), arrows, Tab, Esc, Shift, Ctrl");

// ---- 1. no ROMs: a clear error, no crash, no spinning
section("no ROMs");
{
    const bbc = await makeBbc({ withRoms: false }).run();
    assert.equal(bbc.errors.length, 1);
    assert.match(bbc.errors[0], /ROMs not found: os\.rom, BASIC\.ROM, DFS-1\.2\.rom\. Put .*3d-web\/vms\/bbc-micro-model-b\/files\//);
    assert.equal(bbc.blits, 0);
    console.log(bbc.errors[0]);
}

// ---- 2. boot to the BASIC prompt, type a line; with sound, video format and speed
section("boot and BASIC");
let frameForPpm;
{
    let typedAt = 0, booted = false;
    const bbc = makeBbc({
        onFrame(frame, b) {
            if (!booted && frame === 200) {
                const text = screenText(b.machine.cpu);
                assert.match(text, /BBC Computer 32K/, "banner");
                assert.match(text, /BASIC/, "BASIC");
                assert.match(text, /^>/m, "BASIC prompt");
                console.log(`screen after 200 frames (4 s emulated):\n${indent(text)}`);
                booted = true;
                typedAt = frame;
                b.type('PRINT 2+2\nPRINT "HELLO"\nVDU 7\n');
            }
            if (booted && frame === typedAt + 120) {
                const text = screenText(b.machine.cpu);
                assert.match(text, />PRINT 2\+2\s*\n\s*4\s*\n>PRINT "HELLO"\s*\nHELLO\s*\n>/, `typed lines ran:\n${text}`);
                console.log(`typing:\n${indent(text.split("\n").slice(-6).join("\n"))}`);
                frameForPpm = b.frame;
                b.stop();
            }
        },
    });
    await bbc.run();
    assert.deepEqual(bbc.video, { w: WIDTH, h: HEIGHT });
    assert.deepEqual(bbc.audio, { rate: 48000, bits: 32, channels: 1 });
    assert.ok(bbc.audioBytes > 0, "sound reached enqueueAudio");
    assert.ok(bbc.audioPeak > 0.01, `VDU 7 beep is audible (peak ${bbc.audioPeak})`);
    console.log(`video ${bbc.video.w}x${bbc.video.h} RGBA, audio ${bbc.audio.rate} Hz ${bbc.audio.bits}-bit float mono, ${bbc.audioBytes} bytes, beep peak ${bbc.audioPeak.toFixed(3)}`);
    // The frame is not blank, and no alternate rows are black
    let lit = 0, blankRows = 0;
    for (let y = 0; y < HEIGHT; y++) {
        let rowLit = false;
        for (let x = 0; x < WIDTH; x++) if (frameForPpm[(y * WIDTH + x) * 4] | frameForPpm[(y * WIDTH + x) * 4 + 1] | frameForPpm[(y * WIDTH + x) * 4 + 2]) { lit++; rowLit = true; }
        if (!rowLit) blankRows++;
    }
    console.log(`frame: ${lit} lit pixels, ${blankRows} of ${HEIGHT} rows all black; ppm: ${writePpm("bbc-basic.ppm", frameForPpm)}`);
    assert.ok(lit > 2000);
}

// ---- 3. discs: catalogue drive 0, save a file on drive 1 (its changes must come back through disks.write)
section("discs");
{
    const welcome = new Uint8Array(readFileSync(join(discDir, "Welcome.ssd")));
    const blank = new Uint8Array(102400);   // an empty 40 track single sided DFS disc: 0 files, 400 sectors
    blank[0x106] = 0x01;
    blank[0x107] = 0x90;
    const disks = { "Welcome.ssd": welcome, "blank.ssd": blank };
    let step = 0, at = 0, transcript = "";
    const bbc = makeBbc({
        disks,
        onFrame(frame, b) {
            if (!b.hooked && b.machine) {
                b.hooked = true;
                // What the machine sends to the VDU (where WRCHV points), as jsbeeb's TestMachine collects it
                const cpu = b.machine.cpu, ram = cpu.ramRomOs, wrchv = cpu.model.wrchvAddress;
                cpu.debugInstruction.add((addr) => {
                    if (addr === (ram[wrchv] | (ram[wrchv + 1] << 8))) transcript += cpu.a === 13 ? "\n" : cpu.a >= 32 && cpu.a < 127 ? String.fromCharCode(cpu.a) : "";
                    return false;
                });
            }
            if (step === 0 && frame === 200) {
                transcript = "";
                b.type("*CAT\n");
                step = 1; at = frame;
            } else if (step === 1 && frame === at + 120) {
                assert.match(transcript, /Drive 0/, `catalogue shown:\n${transcript}`);
                assert.match(transcript, /W\.PHOTO/, "catalogue lists the Welcome disc's files");
                console.log(`*CAT (first lines):\n${indent(transcript.split("\n").slice(0, 8).join("\n"))}`);
                transcript = "";
                b.type("*SAVE :1.TESTFIL 3000 3010\n");
                step = 2; at = frame;
            } else if (step === 2 && frame === at + 300) {
                console.log(`*SAVE:\n${indent(transcript)}`);
                transcript = "";
                b.type("*CAT 1\n");
                step = 3; at = frame;
            } else if (step === 3 && frame === at + 150) {
                console.log(`*CAT 1:\n${indent(transcript)}`);
                assert.match(transcript, /TESTFIL/, "the file saved on drive 1 is catalogued");
                b.stop();
            }
        },
    });
    await bbc.run();
    assert.ok(bbc.floppy.length > 0, "floppyStatus reported");
    assert.ok(bbc.diskWrites > 0, "the changed disc image was written back");
    assert.equal(Buffer.from(blank.subarray(8, 15)).toString("latin1").replace(/\s+$/, ""), "TESTFIL", "TESTFIL is in the host disk's catalogue");
    assert.deepEqual(Buffer.from(disks["Welcome.ssd"]), readFileSync(join(discDir, "Welcome.ssd")), "drive 0's disc untouched");
    console.log(`floppy status words: ${[...new Set(bbc.floppy)].join(", ")}; disk writes: ${bbc.diskWrites}`);
}

// ---- 3b. SHIFT+BREAK (Shift held, F12 pressed) boots drive 0's disc
section("SHIFT+BREAK");
{
    const disks = { "Welcome.ssd": new Uint8Array(readFileSync(join(discDir, "Welcome.ssd"))) };
    let transcript = "", step = 0, at = 0;
    const bbc = makeBbc({
        disks,
        onFrame(frame, b) {
            if (!b.hooked && b.machine) {
                b.hooked = true;
                const cpu = b.machine.cpu, ram = cpu.ramRomOs, wrchv = cpu.model.wrchvAddress;
                cpu.debugInstruction.add((addr) => {
                    if (addr === (ram[wrchv] | (ram[wrchv + 1] << 8))) transcript += cpu.a === 13 ? "\n" : cpu.a >= 32 && cpu.a < 127 ? String.fromCharCode(cpu.a) : "";
                    return false;
                });
            }
            if (step === 0 && frame === 150) {
                assert.ok(!/Welcome|WELCOME/i.test(transcript), "an unbooted machine does not show the Welcome disc");
                transcript = "";
                b.down("ShiftLeft");
                b.down("F12");
                b.up("F12");
                step = 1; at = frame;
            } else if (step === 1 && frame === at + 40) {
                b.up("ShiftLeft");
                step = 2;
            } else if (step === 2 && frame === at + 700) {
                console.log(`after SHIFT+BREAK:\n${indent(transcript.split("\n").slice(0, 12).join("\n"))}`);
                assert.match(transcript, /Acorn DFS/, "the machine restarted");
                assert.ok(transcript.length > 150, "the disc's !BOOT ran and printed");
                b.stop();
            }
        },
    });
    await bbc.run();
}

// ---- 4. speed: flat out, whole loop (execute + crop + blit + sound) and execute alone
section("speed");
{
    const frames = 1500;   // 30 s emulated
    const bbc = makeBbc({ onFrame: (frame, b) => frame >= frames && b.stop() });
    await bbc.run();
    const mhzLoop = (frames * 40000) / bbc.seconds / 1e6;
    console.log(`full loop: ${frames} frames (${(frames / 50).toFixed(0)} s emulated) in ${bbc.seconds.toFixed(2)} s = ${mhzLoop.toFixed(1)} virtual MHz (${(mhzLoop / 2 * 100).toFixed(0)} % of a real 2 MHz BBC, x${(mhzLoop / 2).toFixed(1)})`);
    // execute() alone, on the machine the run just left
    const cpu = bbc.machine.cpu;
    const t0 = performance.now();
    for (let i = 0; i < 500; i++) cpu.execute(40000);
    const dt = (performance.now() - t0) / 1000;
    console.log(`execute only: ${((500 * 40000) / dt / 1e6).toFixed(1)} virtual MHz`);
}
console.log("\nbbc smoke test ok");
