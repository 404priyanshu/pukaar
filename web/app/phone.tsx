"use client";

import Image from "next/image";
import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type RefObject,
  type ReactNode,
} from "react";
import {
  ArrowUp,
  BatteryFull,
  Check,
  CheckCheck,
  CircleCheck,
  MessageSquare,
  Pause,
  Phone,
  PhoneCall,
  PhoneIncoming,
  PhoneMissed,
  PhoneOff,
  Play,
  RotateCcw,
  Send,
  Signal,
  SkipForward,
  Volume2,
  VolumeX,
  Wifi,
  X,
  Zap,
} from "lucide-react";
import { allowSound } from "@/lib/listen";
import { type Entry, WhatsApp } from "./channels";
import type { SoundSource } from "./soundscape";
import cues from "./phone-cues.json";
import "./phone.css";

const delivery = [
  { name: "Callback", Icon: PhoneIncoming },
  { name: "WhatsApp", Icon: WhatsApp },
  { name: "SMS", Icon: MessageSquare },
] as const;
type Delivery = (typeof delivery)[number]["name"];

const duration = {
  dial: cues.dial.duration,
  missed: 1800,
  returnCall: cues.ring.duration,
  talk: cues.talk.duration,
  notify: cues.notify.duration,
  text: 2100,
  attach: 5000,
  read: 2100,
  choice: cues.choice.duration,
  confirm: cues.confirm.duration,
  provider: cues.provider.duration,
  ring: cues.ring.duration,
  reply: cues.reply.duration,
  done: 0,
};
type Scene = keyof typeof duration;
type Position = { scene: Scene; ms: number; callTime: number };

function sequence(channel: Entry, report: Delivery): Scene[] {
  const intro: Scene[] =
    channel === "Call"
      ? ["dial", "talk", "notify"]
      : channel === "Missed call"
        ? ["missed", "returnCall", "talk", "notify"]
        : ["text"];
  const finish: Scene[] = report === "Callback" ? ["ring", "reply", "done"] : ["done"];
  return [...intro, "attach", "read", "choice", "confirm", "provider", ...finish];
}

const clock = (ms: number) => "00:" + String(Math.floor(ms / 1000)).padStart(2, "0");
const complaint = "I paid my electricity bill yesterday, but it still shows as unpaid.";
const request = "Can you send a bill photo so I can trace your payment?";
const bill = "/demo/bill.svg";
const billAlt = "Sample electricity bill BL-2048, ₹1,240 paid";

function onVisibilityChange(notify: () => void) {
  document.addEventListener("visibilitychange", notify);
  return () => document.removeEventListener("visibilitychange", notify);
}

// A single clock drives captions, transport and transitions, including the
// parts of the demo with no audio. Each jump discards the previous scene.
type ClockRef = RefObject<(() => number) | null>;
function useDemo(channel: Entry, ready: boolean, clockRef: ClockRef) {
  const [ended, setEnded] = useState(false);
  const [declined, setDeclined] = useState(false);
  const [report, setReport] = useState<Delivery>("Callback");
  const scenes = sequence(ended ? "WhatsApp" : channel, report);
  const byVoice = !ended && (channel === "Call" || channel === "Missed call");
  const [{ scene, ms, callTime }, setPosition] = useState<Position>({
    scene: scenes[0],
    ms: 0,
    callTime: 0,
  });
  const [paused, setPaused] = useState(false);
  const hidden = useSyncExternalStore(
    onVisibilityChange,
    () => document.hidden,
    () => false,
  );
  const [zoom, setZoom] = useState(false);
  const playing = ready && !paused && !hidden && !zoom && scene !== "done";
  const index = scenes.indexOf(scene);
  const next = scenes[index + 1];
  const length = (items: Scene[]) => items.reduce((sum, item) => sum + duration[item], 0);
  const progress = (length(scenes.slice(0, index)) + ms) / length(scenes);
  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    const timer = setInterval(() => {
      const now = performance.now();
      const elapsed = clockRef.current?.();
      const delta = now - last;
      last = now;
      setPosition((p) => {
        if (p.scene !== scene) return p;
        const dt = elapsed === undefined ? delta : Math.max(0, elapsed - p.ms);
        const callTime = p.callTime + (["missed", "returnCall", "dial"].includes(scene) ? 0 : dt);
        return p.ms + dt >= duration[scene]
          ? { scene: next, ms: 0, callTime }
          : { scene, ms: p.ms + dt, callTime };
      });
    }, 80);
    return () => clearInterval(timer);
  }, [scene, next, playing, clockRef]);
  function jump(target: Scene) {
    setPosition((p) => ({ scene: target, ms: 0, callTime: p.callTime }));
    setPaused(false);
  }
  function restart() {
    setReport("Callback");
    setEnded(false);
    setDeclined(false);
    setPosition({ scene: sequence(channel, "Callback")[0], ms: 0, callTime: 0 });
    setPaused(false);
  }
  const clip =
    scene === "returnCall"
      ? cues.ring
      : (scene === "choice" || scene === "confirm") && !byVoice
        ? null
        : scene === "confirm" && report !== "Callback"
          ? null
          : scene in cues
            ? cues[scene as keyof typeof cues]
            : null;
  const line = clip?.lines.filter((item) => item.at <= ms).at(-1);
  return {
    ready,
    line,
    clip,
    byVoice,
    setEnded,
    declined,
    setDeclined,
    progress,
    callTime,
    scene,
    ms,
    report,
    setReport,
    jump,
    next,
    playing,
    paused,
    setPaused,
    zoom,
    setZoom,
    restart,
  };
}
type Demo = ReturnType<typeof useDemo>;

// Decode once per visit. Wait for the whole recording before advancing so
// even a slow connection cannot cut off the first words of a turn.
let recording: Promise<AudioBuffer> | undefined;
function preparePhoneAudio() {
  try {
    const ctx = allowSound();
    recording ??= fetch("/demo/hinglish.mp3")
      .then((r) => r.arrayBuffer())
      .then((bytes) => ctx.decodeAudioData(bytes))
      .catch((error) => {
        // Forget the failure, so the next play can load the audio again.
        recording = undefined;
        throw error;
      });
    return recording;
  } catch (error) {
    return Promise.reject(error);
  }
}

function useDialogue(
  { clip, ms, playing }: Demo,
  clockRef: ClockRef,
  meterRef: RefObject<HTMLSpanElement | null>,
  sourceRef: SoundSource,
  buffer?: AudioBuffer,
) {
  const [muted, setMuted] = useState(false);
  const offset = useRef(0);
  useEffect(() => {
    offset.current = ms;
  }, [ms]);
  useEffect(() => {
    if (!clip || !playing || !buffer || muted) return;
    const ctx = allowSound();
    const voice = ctx.createBufferSource();
    voice.buffer = buffer;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    voice.connect(analyser).connect(ctx.destination);
    const samples = new Float32Array(analyser.fftSize);
    const start = offset.current;
    const origin = ctx.currentTime;
    clockRef.current = () => start + (ctx.currentTime - origin) * 1000;
    voice.start(0, (clip.start + start) / 1000, (clip.duration - start) / 1000);
    sourceRef.current = () => {
      analyser.getFloatTimeDomainData(samples);
      const level = Math.min(1, Math.max(...samples) * 3);
      if (meterRef.current) meterRef.current.style.scale = "1 " + (0.22 + level);
      const agent = clip.lines.filter((l) => l.at <= offset.current).at(-1)?.speaker === "Pukaar";
      return agent ? { agent: level, operator: 0 } : { agent: 0, operator: level };
    };
    return () => {
      clockRef.current = null;
      voice.stop();
      voice.disconnect();
      analyser.disconnect();
      sourceRef.current = undefined;
    };
  }, [clip, playing, sourceRef, buffer, muted, clockRef, meterRef]);
  return { muted: muted || !buffer, toggle: () => setMuted(!muted), failed: !buffer };
}

function Mark() {
  return (
    <span className="phone-mark" aria-hidden>
      <svg
        viewBox="0 0 40 40"
        fill="none"
        stroke="currentColor"
        strokeWidth="5.5"
        strokeLinecap="round"
      >
        <path d="M4 17v7m8-14v20m8-26v32m8-23v14m8-10v6" />
      </svg>
    </span>
  );
}

function StatusBar({ active }: { active?: number }) {
  return (
    <div className="phone-status">
      <span>9:41</span>
      <span className="island">
        {active !== undefined && (
          <>
            <Phone size={12} fill="currentColor" />
            {clock(active)}
            <Bars />
          </>
        )}
      </span>
      <span aria-hidden>
        <Signal size={15} strokeWidth={3} />
        <Wifi size={14} />
        <BatteryFull size={19} />
      </span>
    </div>
  );
}

function Bars() {
  return (
    <span className="voice-bars" aria-hidden>
      {Array.from({ length: 23 }, (_, i) => (
        <i
          key={i}
          style={{
            height:
              5 + 22 * Math.sin((Math.PI * i) / 22) ** 2 * (0.4 + 0.6 * Math.sin(i * 2.34) ** 2),
            animationDelay: -i * 0.31 + "s",
          }}
        />
      ))}
    </span>
  );
}

function CallScreen({
  demo,
  sound,
  meterRef,
}: {
  meterRef: RefObject<HTMLSpanElement | null>;
  demo: Demo;
  sound: ReturnType<typeof useDialogue>;
}) {
  const { scene, ms, jump, restart } = demo;
  const ringing = scene === "ring" || scene === "returnCall";
  const provider = scene === "provider";
  const reply = scene === "reply";
  const finished = scene === "done";
  const missed = scene === "missed";
  const incoming = scene === "ring";
  const status = !demo.ready
    ? "Hinglish · English subtitles"
    : ringing
      ? "Incoming call"
      : missed
        ? "Missed call"
        : finished
          ? "Call ended"
          : scene === "dial" || (provider && ms < 1500)
            ? "Calling…"
            : clock(scene === "notify" ? demo.callTime : provider ? ms - 1500 : ms);
  const caption =
    demo.line?.text ??
    (provider
      ? "Connecting to billing support…"
      : missed
        ? "Pukaar will call you right back."
        : ringing
          ? incoming
            ? "Your bill update is ready."
            : "Returning your missed call."
          : scene === "notify"
            ? "A message from Pukaar"
            : "My bill still shows as unpaid.");
  const receipt = reply && ms >= cues.reply.lines[3].at && ms < cues.reply.lines[4].at;
  const name = provider ? "Nagar Power" : "Pukaar";
  return (
    <div className="call-screen" data-ringing={ringing} data-provider={provider}>
      <div className="call-contact" key={name}>
        {provider ? (
          <span className="phone-mark">
            <Zap fill="currentColor" />
          </span>
        ) : (
          <Mark />
        )}
        <h2>{name}</h2>
        <span className="call-status">
          {missed ? <PhoneMissed size={15} /> : ringing ? <PhoneIncoming size={15} /> : null}
          {status}
        </span>
      </div>
      {receipt && (
        <div className="phone-alert">
          <span>
            <WhatsApp size={24} />
          </span>
          <span>
            <strong>Pukaar</strong> · WhatsApp
            <br />
            Payment confirmed · BL-2048
            <br />
            Complaint 2046
          </span>
        </div>
      )}
      {scene === "notify" && (
        <button className="phone-alert" onClick={() => jump("attach")}>
          <span>
            <WhatsApp size={24} />
          </span>
          <span>
            <strong>Pukaar</strong> · WhatsApp <small>now</small>
            <br />
            {request}
          </span>
        </button>
      )}
      <div className="call-body" key={scene === "notify" ? "talk" : scene} aria-live="polite">
        {finished ? (
          <div className="call-result">
            <CircleCheck size={28} />
            <strong>Payment confirmed</strong>
            <p>₹1,240 · Bill BL-2048</p>
            <p>Complaint 2046</p>
            <p>Balance updates tomorrow.</p>
          </div>
        ) : (
          <>
            {!ringing && !missed && scene !== "dial" && (
              <span className="call-meter" ref={meterRef}>
                <Bars />
              </span>
            )}
            <small>
              {demo.line?.speaker ??
                (provider
                  ? "Pukaar calling for you"
                  : incoming
                    ? "Bill BL-2048"
                    : ringing || missed
                      ? "Pukaar assistant"
                      : "Electricity billing")}
            </small>
            <p key={caption}>{caption}</p>
          </>
        )}
      </div>
      <div className="phone-actions">
        {!demo.ready ? (
          <span>Tap play to start</span>
        ) : ringing ? (
          <>
            <button
              onClick={() => {
                if (incoming) {
                  demo.setDeclined(true);
                  demo.setReport("WhatsApp");
                  jump("done");
                } else {
                  demo.setEnded(true);
                  jump("text");
                }
              }}
            >
              <span className="decline">
                <PhoneOff size={24} />
              </span>
              Decline
            </button>
            <button onClick={() => jump(incoming ? "reply" : "talk")}>
              <span className="accept">
                <Phone size={24} fill="currentColor" />
              </span>
              Answer
            </button>
          </>
        ) : finished ? (
          <button onClick={restart}>
            <span>
              <RotateCcw />
            </span>
            Replay
          </button>
        ) : missed ? (
          <button onClick={() => jump("returnCall")}>
            <span>
              <PhoneIncoming />
            </span>
            Get callback
          </button>
        ) : (
          <>
            <button onClick={sound.toggle} aria-pressed={!sound.muted} disabled={sound.failed}>
              <span>{sound.muted ? <VolumeX /> : <Volume2 />}</span>
              {sound.muted ? "Unmute" : "Mute"}
            </button>
            <button
              onClick={() => {
                if (!reply && !provider) demo.setEnded(true);
                jump(reply ? "done" : provider ? demo.next : "attach");
              }}
            >
              <span className="decline">
                <Phone size={24} fill="currentColor" />
              </span>
              {provider ? "Skip" : "End"}
            </button>
            <button onClick={() => demo.setPaused(!demo.paused)}>
              <span>{demo.paused ? <Play /> : <Pause />}</span>
              {demo.paused ? "Resume" : "Hold"}
            </button>
          </>
        )}
      </div>
    </div>
  );
}

function Message({
  children,
  outgoing = false,
  sending = false,
}: {
  children: ReactNode;
  outgoing?: boolean;
  sending?: boolean;
}) {
  return (
    <div className="bubble" data-out={outgoing}>
      {children}
      <span className="stamp">
        9:41 {outgoing && (sending ? <Check size={13} /> : <CheckCheck size={13} />)}
      </span>
    </div>
  );
}

function Chat({ demo, channel, byVoice }: { demo: Demo; channel: Entry; byVoice: boolean }) {
  const { scene, ms, report, setReport, jump, setZoom } = demo;
  const done = scene === "done";
  const sms = (done ? report : channel) === "SMS";
  const typing = scene === "text" || scene === "read";
  const confirmed = scene === "confirm" || done;
  const sent = scene === "read" || scene === "choice" || confirmed;
  const sameThread = !done || sms === (channel === "SMS");
  const feed = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = feed.current!;
    el.scrollTo({
      top: el.scrollHeight,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
    });
  }, [scene, demo.line]);
  const ChannelIcon = sms ? MessageSquare : WhatsApp;
  return (
    <div className="phone-chat" data-sms={sms}>
      <div className="chat-header">
        <Mark />
        <span>
          <strong>Pukaar</strong>
          <small>{typing ? "typing…" : sms ? "Text message" : "online"}</small>
        </span>
        <span>
          <ChannelIcon size={16} />
          {sms ? "SMS" : "WhatsApp"}
        </span>
      </div>
      <div className="chat-feed" ref={feed} aria-live="polite">
        <small>
          {byVoice && !done ? (
            <>
              <PhoneCall size={12} /> Call in progress
            </>
          ) : (
            "Today"
          )}
        </small>
        {sameThread && (
          <>
            {!byVoice && <Message outgoing>{complaint}</Message>}
            {scene !== "text" && <Message>{sms ? "What’s the bill number?" : request}</Message>}
            {sent && (
              <Message outgoing sending={scene === "read" && ms < 820}>
                {sms ? (
                  "BL-2048"
                ) : (
                  <button
                    className="sent-bill"
                    aria-label="Enlarge bill photo"
                    onClick={() => setZoom(true)}
                  >
                    <Image src={bill} width={720} height={540} alt={billAlt} unoptimized />
                    {scene === "read" && ms < 820 && <span />}
                  </button>
                )}
              </Message>
            )}
            {(scene === "choice" || confirmed) && (
              <Message>
                {byVoice && scene === "choice" ? (
                  demo.line?.text
                ) : (
                  <>
                    {sms ? "Found bill BL-2048." : "Got it. ₹1,240 for bill BL-2048."} I’ll call
                    Nagar Power. How should I update you?
                  </>
                )}
              </Message>
            )}
            {confirmed && (
              <Message outgoing>
                {demo.line?.text ?? (demo.declined ? "Callback" : report) + ", please."}
              </Message>
            )}
          </>
        )}
        {typing && (
          <div className="typing" aria-label="Pukaar is typing">
            <i />
            <i />
            <i />
          </div>
        )}
        {done && (
          <Message>
            <strong>{demo.declined ? "Missed callback · Bill update" : "Payment confirmed"}</strong>
            <br />
            Nagar Power found your ₹1,240 payment for BL-2048. Your balance will update tomorrow.
            <br />
            Complaint 2046
          </Message>
        )}
      </div>
      <div className="chat-actions">
        {scene === "attach" ? (
          <button className="send-bill" onClick={() => jump("read")}>
            {!sms && <Image src={bill} width={48} height={36} alt="" unoptimized />}
            {sms ? "Send BL-2048" : "Send bill photo"}
            <span>{sms ? <ArrowUp size={18} /> : <Send size={16} />}</span>
          </button>
        ) : scene === "choice" ? (
          <div className="reply-options" role="group" aria-label="Report by">
            {delivery.map(({ name, Icon }) => (
              <button
                key={name}
                onClick={() => {
                  setReport(name);
                  jump("confirm");
                }}
              >
                <Icon size={14} />
                {name}
              </button>
            ))}
          </div>
        ) : done ? (
          <button className="chat-restart" aria-label="Replay conversation" onClick={demo.restart}>
            <RotateCcw size={15} />
            Replay demo
          </button>
        ) : (
          <small>
            {scene === "confirm"
              ? "Calling Nagar Power…"
              : scene === "text"
                ? "Message delivered"
                : sms
                  ? "Checking bill number…"
                  : "Reading bill photo…"}
          </small>
        )}
      </div>
    </div>
  );
}

function BillViewer({ close }: { close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      className="bill-viewer"
      ref={ref}
      aria-label="Sample bill photo"
      onClose={close}
      onClick={() => ref.current?.close()}
    >
      <Image src={bill} alt={billAlt} width={720} height={540} unoptimized />
      <button aria-label="Close bill photo">
        <X size={18} />
      </button>
    </dialog>
  );
}

export function ChannelPreview({ channel, source }: { channel: Entry; source: SoundSource }) {
  const [started, start] = useState(false);
  const [buffer, setBuffer] = useState<AudioBuffer>();
  const [failed, setFailed] = useState(false);
  const ready = !!buffer || failed;
  const clockRef = useRef<(() => number) | null>(null);
  const meterRef = useRef<HTMLSpanElement>(null);
  const demo = useDemo(channel, ready, clockRef);
  const { scene, playing, restart, jump, report } = demo;
  const sound = useDialogue(demo, clockRef, meterRef, source, buffer);
  const { byVoice, callTime } = demo;
  const done = scene === "done";
  const chat =
    ["text", "attach", "read", "choice", "confirm"].includes(scene) ||
    (done && report !== "Callback");
  const label = done
    ? "Demo complete"
    : scene === "provider"
      ? "Provider call"
      : scene === "ring" || scene === "reply"
        ? "Callback"
        : scene === "choice"
          ? "Choose an update"
          : chat
            ? channel === "SMS"
              ? "SMS"
              : "WhatsApp"
            : scene === "missed"
              ? "Missed call"
              : "Phone call";
  const playLabel = done ? "Replay demo" : demo.paused ? "Resume demo" : "Pause demo";
  return (
    <div className="walkthrough" data-playing={playing}>
      <div className="handset" inert={!ready}>
        <div className="phone-glass" data-chat={chat}>
          <StatusBar active={byVoice && chat && !done ? callTime : undefined} />
          {chat ? (
            <Chat channel={channel} demo={demo} byVoice={byVoice} />
          ) : (
            <CallScreen meterRef={meterRef} demo={demo} sound={sound} />
          )}
        </div>
      </div>
      {!ready ? (
        <button
          className="start-dialogue"
          disabled={started}
          onClick={() => {
            start(true);
            preparePhoneAudio().then(setBuffer, () => setFailed(true));
          }}
        >
          <Play size={14} fill="currentColor" />
          {started ? "Loading audio…" : "Play Hinglish demo"}
        </button>
      ) : (
        <div className="demo-controls">
          <button title="Restart demo" aria-label="Restart demo" onClick={restart}>
            <RotateCcw size={15} />
          </button>
          <button
            aria-label={playLabel}
            title={playLabel}
            onClick={() => (done ? restart() : demo.setPaused(!demo.paused))}
          >
            {playing ? (
              <Pause size={14} fill="currentColor" />
            ) : (
              <Play size={14} fill="currentColor" />
            )}
          </button>
          <div className="demo-label">
            <span key={label}>{label}</span>
            <div>
              <i style={{ width: demo.progress * 100 + "%" }} />
            </div>
          </div>
          <button
            aria-label="Next scene"
            title="Next scene"
            disabled={done}
            onClick={() => jump(demo.next)}
          >
            <SkipForward size={15} />
          </button>
          <button
            aria-label={
              sound.failed
                ? "Audio unavailable"
                : sound.muted
                  ? "Enable demo sound"
                  : "Mute demo sound"
            }
            title={sound.failed ? "Audio unavailable" : sound.muted ? "Enable sound" : "Mute sound"}
            disabled={sound.failed}
            onClick={sound.toggle}
          >
            {sound.muted ? <VolumeX size={17} /> : <Volume2 size={17} />}
          </button>
        </div>
      )}
      {demo.zoom && <BillViewer close={() => demo.setZoom(false)} />}
    </div>
  );
}
