/** How loud each voice is right now, from 0 to 1. */
export type Levels = { agent: number; operator: number };
export type Speaker = keyof Levels;
export type Listening = { levels: () => Levels; stop: () => void };

const SPEAKERS: Speaker[] = ["agent", "operator"];
const SAMPLE_RATE = { agent: 24000, operator: 16000 };
// Pukaar is on the left of the page and the operator on the right. So are their voices.
const SIDE = { agent: -0.4, operator: 0.4 };
// Sound that arrives late has this much time to catch up.
const HEAD_START_SECONDS = 0.2;

let context: AudioContext | null = null;

/** Browsers only play sound after a click, so call this from the click. */
export function allowSound(): AudioContext {
  context ??= new AudioContext();
  void context.resume();
  return context;
}

export const soundIsOn = () => context?.state === "running";

function meter(analyser: AnalyserNode): () => number {
  const samples = new Float32Array(analyser.fftSize);
  return () => {
    analyser.getFloatTimeDomainData(samples);
    const power = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
    return Math.min(1, Math.sqrt(power) * 7) ** 0.75;
  };
}

function connectVoice(sound: AudioContext, speaker: Speaker) {
  const analyser = sound.createAnalyser();
  analyser.fftSize = 1024;
  const panner = sound.createStereoPanner();
  panner.pan.value = SIDE[speaker];
  analyser.connect(panner).connect(sound.destination);
  return { input: analyser as AudioNode, level: meter(analyser) };
}

/** Play a live demo call. `onEnd` says whether any sound arrived. */
export function listenToCall(
  id: string,
  key: string,
  onEnd: (heard: boolean) => void,
): Listening {
  const sound = allowSound();
  const voices = {
    agent: { ...connectVoice(sound, "agent"), playUntil: 0 },
    operator: { ...connectVoice(sound, "operator"), playUntil: 0 },
  };
  const socket = new WebSocket(
    `${window.location.origin.replace(/^http/, "ws")}/api/calls/${encodeURIComponent(id)}/listen`,
  );
  socket.binaryType = "arraybuffer";
  let heard = false;
  let stopped = false;

  socket.onopen = () => socket.send(key);
  socket.onmessage = ({ data }: MessageEvent<ArrayBuffer>) => {
    heard = true;
    // The first two bytes say who is speaking.
    const speaker = SPEAKERS[new Uint8Array(data)[0]];
    const samples = new Int16Array(data, 2);
    const voice = voices[speaker];
    // While the sound is off, nothing is saved up for later.
    if (!samples.length || sound.state !== "running") return;
    const buffer = sound.createBuffer(1, samples.length, SAMPLE_RATE[speaker]);
    buffer.getChannelData(0).set(Float32Array.from(samples, (sample) => sample / 32768));
    const piece = sound.createBufferSource();
    piece.buffer = buffer;
    piece.connect(voice.input);
    if (voice.playUntil < sound.currentTime + 0.01) {
      voice.playUntil = sound.currentTime + HEAD_START_SECONDS;
    }
    piece.start(voice.playUntil);
    voice.playUntil += buffer.duration;
  };
  socket.onclose = () => {
    if (!stopped) onEnd(heard);
  };

  return {
    levels: () => ({ agent: voices.agent.level(), operator: voices.operator.level() }),
    stop: () => {
      stopped = true;
      socket.close();
      SPEAKERS.forEach((speaker) => voices[speaker].input.disconnect());
    },
  };
}

/** Connect a recorded call. Pukaar is on its left channel and the operator on its right. */
export function meterRecording(player: HTMLMediaElement): () => Levels {
  const sound = allowSound();
  const split = sound.createChannelSplitter(2);
  sound.createMediaElementSource(player).connect(split);
  const levels = SPEAKERS.map((speaker, channel) => {
    const voice = connectVoice(sound, speaker);
    split.connect(voice.input, channel);
    return voice.level;
  });
  return () => ({ agent: levels[0](), operator: levels[1]() });
}
