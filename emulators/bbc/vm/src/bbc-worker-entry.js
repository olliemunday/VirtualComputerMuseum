// The BBC Micro module for 3d-web's emulator worker (src/vm/worker.ts). jsbeeb (external-sources/jsbeeb) is plain
// JavaScript, so there is no wasm: this file stands in for the Emscripten glue, as emulators/apple2/vm/src/apple2.js
// does. It follows the same contract: a default export createModule(module) that exposes module.HEAPU8 and
// module.FS (worker.ts puts the page's files in it from module.preRun), calls module.onRuntimeInitialized, and then
// runs the machine's main loop forever, sleeping in workerApi.sleep, using the global `workerApi` the worker defines.
//
// What is used of jsbeeb: the CPU of a model (6502.js through models.js, with the VIAs, 8271 FDC, CRTC and so on),
// Video (video.js), SoundChip (soundchip.js) with jsbeeb's own output filters and resampler, the disc loaders
// (fdc.js). Not used: the page (web/), TestMachine/MachineSession (they need Node), the debugger, VDFS.
import { findModel } from "../../../../external-sources/jsbeeb/src/models.js";
import { machineSpec, nullIo } from "../../../../external-sources/jsbeeb/src/machine-spec.js";
import { Video } from "../../../../external-sources/jsbeeb/src/video.js";
import { SoundChip } from "../../../../external-sources/jsbeeb/src/soundchip.js";
import { discFor } from "../../../../external-sources/jsbeeb/src/fdc.js";
import { keyCodes } from "../../../../external-sources/jsbeeb/src/keymap.js";
import { PolyphaseResampler } from "../../../../external-sources/jsbeeb/src/resampler.js";
import {
    AudioOutputs,
    ResamplerCutoffOfOutputRate,
    outputStages,
} from "../../../../external-sources/jsbeeb/src/audio-output.js";
import { ADB_KEY_CODES } from "../../../../3d-web/src/vm/adb-keys.ts";
import { PC_KEY_CODES } from "../../../../3d-web/src/vm/pc-keys.ts";
import { clearFiles, hasFile, setFile } from "./node-shims.js";

// jsbeeb's Video draws 1024 x 625 RGBA pixels. Its own RGB-monitor display shows columns 80..976 and rows 12..612
// (video.js leftBorder/rightBorder/topBorder/bottomBorder; passthrough-filter.js visibleWidth 896, visibleHeight 600),
// and so do we, as a fixed crop so the picture size never changes.
const FB_WIDTH = 1024, FB_HEIGHT = 625;
const CROP_X = 5 * 16, CROP_Y = 12;
export const WIDTH = 896, HEIGHT = 600;
const SAMPLE_RATE = 48000;
const FPS = 50;                       // PAL fields per second
const FRAME_SECONDS = 1 / FPS;
const OUTPUT_TAPS = 101;              // jsbeeb's page uses 201; this costs half as much, with the same cutoff

// The "heap" the worker reads pixels, sound and disc images from (worker.ts blit/enqueueAudio/disks.read take
// pointers into module.HEAPU8). Never zero: blit() ignores a null pointer.
const AUDIO_PTR = 0x1000, AUDIO_MAX = 0xf000;
const FRAME_PTR = 0x10000, FRAME_BYTES = WIDTH * HEIGHT * 4;
const DISK_PTR = 0x240000;
const HEAP_BYTES = 0xc00000;

// Host key codes (workerApi.getInputValue(keyCodeAddr)) back to KeyboardEvent.code names. host.ts picks the table
// by emulator name; an emulator it does not list gets the ADB (Mac) one, so `--keys adb` is what works until host.ts
// lists 'bbc' with PC_KEY_CODES (then vms.ts passes `--keys pc`).
const KNOWN_KEYS = new Set(Object.values(keyCodes));
function invert(table) {
    const out = new Map();
    for (const [name, number] of Object.entries(table)) if (KNOWN_KEYS.has(name) && !out.has(number)) out.set(number, name);
    return out;
}
const KEY_TABLES = { adb: invert(ADB_KEY_CODES), pc: invert(PC_KEY_CODES) };

function parseArgs(args) {
    const options = { model: "B-DFS1.2", keys: "adb", layout: "natural", turbo: false, disc: [] };
    for (let i = 0; i < args.length; i++) {
        const arg = args[i];
        if (arg === "--model") options.model = args[++i];
        else if (arg === "--keys") options.keys = args[++i];
        else if (arg === "--layout") options.layout = args[++i];   // "natural" (by character, as printed on a PC key) or "physical"
        else if (arg === "--disc0") options.disc[0] = args[++i];
        else if (arg === "--disc1") options.disc[1] = args[++i];
        else if (arg === "--turbo") options.turbo = true;   // no pacing: as fast as the host allows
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
            const path = `${parent === "/" ? "" : parent}/${name}`.replace(/^\/+/, "");
            files.set(path, data);
        },
        // The worker's saved-files code only touches the file system when the VM keeps files; this one does not.
        readdir: () => [],
    };
}

export default async function createModule(module) {
    const fs = makeFs();
    module.FS = fs;
    let heap = new Uint8Array(HEAP_BYTES);
    Object.defineProperty(module, "HEAPU8", { get: () => heap });
    for (const hook of module.preRun ?? []) hook();

    const api = globalThis.workerApi;
    const options = parseArgs(module.arguments ?? []);
    const model = findModel(options.model);
    if (!model) {
        api.reportError(`BBC Micro: unknown model "${options.model}"`);
        return;
    }
    const needed = model.os.filter((rom) => rom);   // os.rom, BASIC.ROM, b/DFS-1.2.rom for "B-DFS1.2"
    const missing = needed.filter((name) => !fs.files.has(`roms/${name}`));
    if (missing.length) {
        // The page leaves out an optional file that is not on the server (404); say which ones, and stay idle.
        api.reportError(
            `BBC Micro ROMs not found: ${missing.map((name) => name.split("/").pop()).join(", ")}. Put the MOS 1.20 (os.rom), BASIC II (BASIC.ROM) and DFS 1.2 ` +
                `(DFS-1.2.rom) images in 3d-web/vms/bbc-micro-model-b/files/ (see emulators/bbc/vm/README.md).`,
        );
        return;
    }
    clearFiles();
    for (const [path, data] of fs.files) if (path.startsWith("roms/")) setFile(path, new Uint8Array(data));

    const machine = await buildMachine(model, api, options, () => heap, (bytes) => (heap = bytes));
    module.bbc = machine;   // for the Node tests
    module.onRuntimeInitialized?.();
    run(machine, api, options);
}

async function buildMachine(model, api, options, getHeap, setHeap) {
    // --- video: crop the visible area out of the 1024 x 625 framebuffer, inside the paint callback
    // (the framebuffer is cleared after it) into the heap, where the worker's blit() reads it.
    const state = { painted: false, frames: 0 };
    const fb8 = (video) => new Uint8Array(video.fb32.buffer, video.fb32.byteOffset, video.fb32.byteLength);
    const video = new Video(
        model.isMaster,
        FB_WIDTH * FB_HEIGHT,
        function paint() {
            const src = fb8(this);
            const dst = getHeap();
            const rowBytes = WIDTH * 4;
            for (let y = 0; y < HEIGHT; y++) {
                const from = ((y + CROP_Y) * FB_WIDTH + CROP_X) * 4;
                dst.set(src.subarray(from, from + rowBytes), FRAME_PTR + y * rowBytes);
            }
            state.painted = true;
            state.frames++;
        },
        { hasVideoNula: false },
    );

    // --- sound: the chip renders at 500 kHz; jsbeeb's board filters then its polyphase resampler bring it to 48 kHz
    const chunks = [];
    let chunkSamples = 0;
    const soundChip = new SoundChip((buffer) => {
        chunks.push(buffer.slice());
        chunkSamples += buffer.length;
    });
    const inputRate = soundChip.soundchipFreq;
    const filters = outputStages(inputRate, AudioOutputs.board);
    const resampler = new PolyphaseResampler(inputRate, ResamplerCutoffOfOutputRate * SAMPLE_RATE, { taps: OUTPUT_TAPS });
    const ratio = inputRate / SAMPLE_RATE;
    let pending = new Float32Array(32768), pendingLen = 0, phase = 0;
    const audio = {
        /** After a slice: filters what the chip rendered and returns the 48 kHz samples that are complete (or null). */
        collect() {
            soundChip.catchUp();
            if (chunkSamples) {
                if (pendingLen + chunkSamples > pending.length) {
                    const grown = new Float32Array((pendingLen + chunkSamples) * 2);
                    grown.set(pending.subarray(0, pendingLen));
                    pending = grown;
                }
                for (const chunk of chunks) {
                    pending.set(chunk, pendingLen);
                    pendingLen += chunk.length;
                }
                chunks.length = 0;
                chunkSamples = 0;
                // Filter the whole new stretch at once (the filters keep their own state).
                for (const filter of filters) filter.process(pending, audio.filtered, pendingLen - audio.filtered);
                audio.filtered = pendingLen;
            }
            const count = Math.floor((pendingLen - phase) / ratio);
            if (count <= 0) return null;
            const used = Math.floor(phase + count * ratio);
            resampler.reserve(used);
            resampler.buffer.set(pending.subarray(0, used), resampler.inputOffset);
            const out = new Float32Array(Math.min(count, AUDIO_MAX / 4));
            resampler.read(out, phase, ratio);
            resampler.commit();
            phase = phase + out.length * ratio - used;
            pending.copyWithin(0, used, pendingLen);
            pendingLen -= used;
            audio.filtered = pendingLen;
            return out;
        },
        filtered: 0,
    };

    // --- the machine
    const cpu = new model.Cpu(model, {
        ...nullIo({ video, soundChip, model }),
        config: machineSpec({ keyLayout: options.layout }),
    });
    await cpu.initialise();

    // --- discs
    const drives = [];
    const names = api.disks.names();
    const discApi = {
        /** Puts the disc image called `name` (workerApi.disks) in drive `index`; returns false if there is none by that name. */
        insert(index, name, readOnly = false) {
            const id = api.disks.open(name);
            if (id < 0) return false;
            const size = api.disks.size(id);
            if (DISK_PTR + size > getHeap().length) setHeap(growHeap(getHeap(), DISK_PTR + size));
            api.disks.read(id, DISK_PTR, 0, size);
            const data = getHeap().slice(DISK_PTR, DISK_PTR + size);
            const writable = /\.(ssd|dsd)$/i.test(name);   // only these report writes back as a whole sector image
            const entry = { id, name, dirty: null, lastFlush: 0, size };
            const disc = discFor(name, data, writable ? (image) => (entry.dirty = image) : undefined);
            disc.isWriteable = !readOnly && writable;
            cpu.fdc.loadDisc(index, disc);
            drives[index]?.id !== undefined && drives[index] !== entry && api.disks.close(drives[index].id);
            drives[index] = entry;
            return true;
        },
        eject(index) {
            cpu.fdc.loadDisc(index, null);
            if (drives[index]) api.disks.close(drives[index].id);
            drives[index] = undefined;
        },
        /** Writes a changed disc image back to the page's disk (it keeps the changes in the browser). */
        flush(force = false, now = performance.now()) {
            for (const entry of drives) {
                if (!entry?.dirty || (!force && now - entry.lastFlush < 1000)) continue;
                const image = entry.dirty;
                entry.dirty = null;
                entry.lastFlush = now;
                const length = Math.min(image.length, entry.size);
                if (DISK_PTR + length > getHeap().length) setHeap(growHeap(getHeap(), DISK_PTR + length));
                getHeap().set(image.subarray(0, length), DISK_PTR);
                api.disks.write(entry.id, DISK_PTR, 0, length);
            }
        },
    };
    for (let drive = 0; drive < 2; drive++) {
        const name = options.disc[drive] ?? (options.disc.length ? undefined : names[drive]);
        if (name && !discApi.insert(drive, name)) api.reportError(`BBC Micro: disc "${name}" not found`);
    }
    return { cpu, video, soundChip, audio, state, discs: discApi, model, getHeap };
}

function growHeap(heap, needed) {
    const bigger = new Uint8Array(needed + 0x10000);
    bigger.set(heap);
    return bigger;
}

// jsbeeb's "natural" layout binds the character a host key types, not its position, so a PC's Shift+2 gives the
// BBC's `"` as the player expects. The host sends positions (KeyboardEvent.code), so the characters come from a
// US PC keyboard: [unshifted, shifted]. Keys that type no character (and Backquote, which jsbeeb makes the pound
// sign) are passed by name.
const US_CHARACTERS = {
    Digit1: "1!", Digit2: "2@", Digit3: "3#", Digit4: "4$", Digit5: "5%", Digit6: "6^", Digit7: "7&", Digit8: "8*",
    Digit9: "9(", Digit0: "0)", Minus: "-_", Equal: "=+", BracketLeft: "[{", BracketRight: "]}", Backslash: "\\|",
    Semicolon: ";:", Quote: "'\"", Comma: ",<", Period: ".>", Slash: "/?",
};
for (const letter of "ABCDEFGHIJKLMNOPQRSTUVWXYZ") US_CHARACTERS[`Key${letter}`] = letter.toLowerCase() + letter;

/** Host key event -> jsbeeb. F12 is BREAK (reset while held); with Shift held the MOS boots the disc. */
function makeKeyboard(cpu, table, layout) {
    const shifts = new Set();
    const pressed = new Map();   // host key name -> the key name or character it was pressed as
    return function key(code, down) {
        const name = table.get(code);
        if (!name) return;
        if (name === keyCodes.F12) {   // BREAK
            cpu.setReset(down);
            return;
        }
        if (name === keyCodes.SHIFT_LEFT || name === keyCodes.SHIFT_RIGHT) {
            if (down) shifts.add(name); else shifts.delete(name);
        }
        if (!down) {
            cpu.keyboardInterface.keyUp(pressed.get(name) ?? name);
            pressed.delete(name);
            return;
        }
        const shift = shifts.size > 0;
        const pair = layout === "natural" ? US_CHARACTERS[name] : undefined;
        const as = pair ? pair[shift ? 1 : 0] : name;
        pressed.set(name, as);
        cpu.keyboardInterface.keyDown(as, shift);
    };
}

function run({ cpu, audio, state, discs, model, getHeap }, api, options) {
    const addr = api.InputBufferAddresses;
    api.didOpenVideo(WIDTH, HEIGHT);
    api.didOpenAudio(SAMPLE_RATE, 32, 1);
    const key = makeKeyboard(cpu, KEY_TABLES[options.keys] ?? KEY_TABLES.adb, options.layout);
    const cyclesPerSlice = Math.round(model.cyclesPerSecond * FRAME_SECONDS);

    // The page hands over one key event per lock: take it whenever the lock is ours.
    const pollInput = () => {
        if (!api.acquireInputLock()) return;
        if (api.getInputValue(addr.keyEventFlagAddr)) key(api.getInputValue(addr.keyCodeAddr), api.getInputValue(addr.keyStateAddr) === 1);
        api.releaseInputLock();
    };
    // A disc swap the page asked for (shared.ts packFloppyAction): disk index + 1, drive, action 1 insert / 2 eject, bit 28 read-only.
    const pollFloppy = () => {
        const word = api.consumeFloppyAction?.() | 0;
        if (!word) return;
        const drive = (word >> 16) & 0xff, action = (word >> 24) & 0xf, readOnly = (word & (1 << 28)) !== 0;
        if (drive > 1) return;
        if (action === 1) {
            const name = api.disks.names()[(word & 0xffff) - 1];
            if (name) discs.insert(drive, name, readOnly);
        } else if (action === 2) discs.eject(drive);
    };
    let floppyStatus = -1;
    const reportFloppies = () => {
        // Drive i: bit 2i the motor (LED), bit 2i+1 a disc in.
        const motor = cpu.fdc.motorOn;
        let status = 0;
        for (let i = 0; i < 2; i++) status |= (motor[i] ? 1 : 0) << (i * 2) | (cpu.fdc.drives[i]?.disc ? 1 : 0) << (i * 2 + 1);
        if (status !== floppyStatus) { floppyStatus = status; api.floppyStatus?.(status); }
    };

    let deadline = performance.now();
    let statStart = deadline, statCycles = 0, cycles = 0;
    for (;;) {
        pollInput();
        pollFloppy();
        if (api.consumeReset?.()) cpu.reset(true);
        state.painted = false;
        try {
            cpu.execute(cyclesPerSlice);
        } catch (error) {
            api.reportError(`BBC Micro stopped: ${error instanceof Error ? error.message : error}`);
            return;
        }
        cycles += cyclesPerSlice;
        if (state.painted) api.blit(FRAME_PTR, FRAME_BYTES);
        const samples = audio.collect();
        // Drop a block rather than let the page's buffer fall more than 0.25 s behind.
        if (samples?.length && api.audioBufferSize() < SAMPLE_RATE) {
            new Float32Array(getHeap().buffer, AUDIO_PTR, samples.length).set(samples);   // little-endian float32, mono
            api.enqueueAudio(AUDIO_PTR, samples.length * 4);
        }
        discs.flush();
        reportFloppies();

        const now = performance.now();
        if (now - statStart >= 1000) {
            api.reportSpeed?.(Math.round(((cycles - statCycles) / ((now - statStart) / 1000) / model.cyclesPerSecond) * 100));
            statStart = now;
            statCycles = cycles;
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
