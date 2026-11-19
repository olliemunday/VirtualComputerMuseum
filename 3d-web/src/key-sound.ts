// Keyboard sounds: a soft synthesised key clack on every press and a lighter one on release.
// Played from the desk keyboard whenever a key moves, so it covers clicking keys on the model and
// typing straight into the VM (which the desk keyboard mirrors). No audio files: the sound is
// built from a short burst of filtered noise plus a low thump.

let context: AudioContext | null = null;
let noise: AudioBuffer | null = null;
let enabled = true;

export const keySound = {
  get enabled() { return enabled; },
  set enabled(v: boolean) { enabled = v; },
};

function ctx(): AudioContext | null {
  if (!context) {
    try { context = new AudioContext({ latencyHint: 'interactive' }); } catch { return null; }
  }
  if (context.state === 'suspended') void context.resume();
  return context;
}

/** Play the sound of a key going down (or up). `loud` scales it (e.g. for the space bar). */
export function playKey(down: boolean, loud = 1) {
  if (!enabled) return;
  const c = ctx();
  if (!c) return;
  if (!noise) {
    noise = c.createBuffer(1, Math.floor(c.sampleRate * 0.05), c.sampleRate);
    const d = noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  const t = c.currentTime;
  const vary = 0.9 + Math.random() * 0.2;
  const gain = (down ? 0.32 : 0.16) * loud;

  // The click: a short burst of band-passed noise.
  const src = c.createBufferSource();
  src.buffer = noise;
  const band = c.createBiquadFilter();
  band.type = 'bandpass';
  band.frequency.value = (down ? 1900 : 3200) * vary;
  band.Q.value = 0.9;
  const env = c.createGain();
  env.gain.setValueAtTime(gain, t);
  env.gain.exponentialRampToValueAtTime(0.0001, t + (down ? 0.03 : 0.018));
  src.connect(band).connect(env).connect(c.destination);
  src.start(t);
  src.stop(t + 0.05);

  // The thock: a quick low thump as the key bottoms out.
  if (down) {
    const osc = c.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(190 * vary, t);
    osc.frequency.exponentialRampToValueAtTime(70, t + 0.05);
    const og = c.createGain();
    og.gain.setValueAtTime(0.35 * loud, t);
    og.gain.exponentialRampToValueAtTime(0.0001, t + 0.06);
    osc.connect(og).connect(c.destination);
    osc.start(t);
    osc.stop(t + 0.07);
  }
}
