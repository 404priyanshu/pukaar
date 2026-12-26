"use client";

import { useEffect, useRef, useState } from "react";
import { ListMusic, Pause, Play, RotateCcw, SkipForward, X, CheckCheck } from "lucide-react";
import { clock } from "./sheet";
import peaks from "./demo/peaks.json";
import recording from "./demo/recording.json";
import { meterRecording, allowSound, type Levels } from "@/lib/listen";

export type Playback = {
  time: number;
  playing: boolean;
  ended: boolean;
  levels?: () => Levels;
};

// The heights come from the recording. Animate the envelope around the
// playhead and the pointer without re-rendering React on every frame.
function Waveform({
  audio,
  playing,
  time,
  length,
  seek,
}: {
  audio: React.RefObject<HTMLAudioElement | null>;
  playing: boolean;
  time: number;
  length: number;
  seek: (time: number) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const element = canvas.current!,
      track = element.parentElement!,
      player = audio.current!;
    const pen = element.getContext("2d")!;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0,
      w = 0,
      h = 0,
      aim = -1,
      hover = 0,
      last = 0;
    function paint(now: number) {
      frame = 0;
      const progress = player.currentTime / (player.duration || length);
      hover += ((aim >= 0 ? 1 : 0) - hover) * 0.22;
      const step = w / Math.max(1, Math.floor(w / 4));
      pen.clearRect(0, 0, w, h);
      for (let x = step / 2; x < w; x += step) {
        const u = x / w;
        const peak = peaks[Math.floor(u * peaks.length)] / 46;
        const pulse = reduce.matches ? 0 : Math.sin((7 * now) / 1000 - u * 28);
        const focus = hover * Math.exp(-((u - last) ** 2) * 190);
        const voice = playing ? Math.exp(-((u - progress) ** 2) * 110) : 0;
        const wave = 0.62 + 0.18 * Math.sin(24 * u + 0.4) + 0.2 * Math.cos(37 * u);
        const height = Math.min(
          h - 2,
          3 + h * 0.73 * peak * wave * (0.87 + focus * 0.9 + voice * (0.88 + pulse * 0.64)),
        );
        pen.fillStyle = u < progress ? "#f15125" : focus > 0.25 ? "#ef9e75" : "#a5a49f";
        pen.beginPath();
        pen.roundRect(x - 1.15, (h - height) / 2, 2.3, height, 1.15);
        pen.fill();
      }
      if (playing || Math.abs(hover - (aim >= 0 ? 1 : 0)) > 0.01)
        frame = requestAnimationFrame(paint);
    }
    function wake() {
      if (!frame) frame = requestAnimationFrame(paint);
    }
    function move(e: PointerEvent) {
      aim = last = (e.clientX - track.getBoundingClientRect().left) / w;
      wake();
    }
    function leave() {
      aim = -1;
      wake();
    }
    const observer = new ResizeObserver(() => {
      const dpr = Math.min(2, devicePixelRatio);
      w = element.clientWidth;
      h = element.clientHeight;
      element.width = w * dpr;
      element.height = h * dpr;
      pen.scale(dpr, dpr);
      wake();
    });
    observer.observe(element);
    track.addEventListener("pointermove", move);
    track.addEventListener("pointerleave", leave);
    player.addEventListener("seeked", wake);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      track.removeEventListener("pointermove", move);
      track.removeEventListener("pointerleave", leave);
      player.removeEventListener("seeked", wake);
    };
  }, [playing, length, audio]);
  return (
    <div className="scrubber">
      <canvas ref={canvas} aria-hidden />
      <input
        type="range"
        min="0"
        max={length}
        step="0.1"
        value={time}
        aria-label="Seek through sample call"
        aria-valuetext={clock(Math.floor(time))}
        onChange={(event) => seek(event.target.valueAsNumber)}
      />
    </div>
  );
}

export function Player({
  onPlayback,
  onSound,
}: {
  onPlayback?: (state: Playback) => void;
  onSound?: (meter: (() => Levels) | undefined) => void;
}) {
  const audio = useRef<HTMLAudioElement>(null);
  const meter = useRef<() => Levels>(undefined);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(recording.seconds);
  const [expanded, setExpanded] = useState(false);
  const [error, setError] = useState(false);
  const ended = time >= length;
  const active = recording.lines.findIndex((line) => line.at > time);
  const check = recording.checks.findLast((item) => item.at <= time)?.check;
  const script = useRef<HTMLOListElement>(null);

  useEffect(() => {
    const player = audio.current!;
    return () => player.pause();
  }, []);

  useEffect(() => {
    const list = script.current;
    const line = list?.children[active] as HTMLElement | undefined;
    if (expanded && line && list) list.scrollTop = line.offsetTop - 10;
  }, [active, expanded]);

  function update() {
    const player = audio.current;
    if (!player) return;
    setPlaying(!player.paused);
    setTime(player.ended ? Math.round(player.duration) : player.currentTime);
    onSound?.(player.paused ? undefined : meter.current);
    onPlayback?.({
      time: player.currentTime,
      playing: !player.paused,
      ended: player.ended,
      levels: meter.current,
    });
  }

  async function toggle() {
    const player = audio.current!;
    if (!player.paused) return player.pause();
    try {
      setError(false);
      if (player.error) player.load();
      if (window.AudioContext) {
        allowSound();
        meter.current ??= meterRecording(player);
      }
      await player.play();
    } catch {
      setError(true);
    }
  }

  function jump(seconds: number) {
    audio.current!.currentTime = seconds;
    if (audio.current!.paused) void toggle();
  }

  const showCaption = !onPlayback && (playing || time > 0 || expanded);
  const captions = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const panel = captions.current;
    if (panel && panel.getBoundingClientRect().bottom > innerHeight) {
      panel.scrollIntoView({
        block: "nearest",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    }
  }, [expanded, showCaption]);
  return (
    <div className="recording" data-playing={playing}>
      <audio
        ref={audio}
        src="/demo/call.mp3"
        preload="metadata"
        onLoadedMetadata={(event) => setLength(event.currentTarget.duration)}
        onTimeUpdate={update}
        onSeeked={update}
        onPlay={update}
        onPause={update}
        onEnded={update}
      />
      <div className="player">
        <button
          className="play"
          onClick={toggle}
          aria-label={playing ? "Pause sample call" : "Play sample call"}
        >
          <span key={playing ? "pause" : ended ? "replay" : "start"}>
            {playing ? (
              <Pause fill="currentColor" />
            ) : ended ? (
              <RotateCcw />
            ) : (
              <Play fill="currentColor" />
            )}
          </span>
        </button>
        <div className="track-title">Sample call</div>
        <Waveform
          seek={(seconds) => {
            audio.current!.currentTime = seconds;
            setTime(seconds);
          }}
          audio={audio}
          time={time}
          length={length}
          playing={playing}
        />
        <div className="counter">
          {clock(Math.floor(time))}
          <span> / {clock(Math.round(length))}</span>
        </div>
        {!onPlayback && (
          <button
            className="read"
            title={expanded ? "Hide transcript" : "Transcript"}
            aria-label="Transcript"
            aria-expanded={expanded}
            aria-controls="script"
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <X size={17} /> : <ListMusic size={18} />}
          </button>
        )}
      </div>
      {error && <p role="alert">Audio couldn’t load. Press play to try again.</p>}
      {showCaption && (
        <div className="captions" ref={captions}>
          <div className="chapter">
            {check ? (
              <span key={check.number + check.confirmed}>
                {check.confirmed && <CheckCheck size={15} />}
                {check.confirmed ? "Confirmed" : check.read_back ? "Read back" : "Heard"} ·{" "}
                {check.number}
              </span>
            ) : (
              <span>Power outage · Hindi</span>
            )}
            <button onClick={() => jump(36.1)}>
              <SkipForward size={14} /> {time < 36 ? "Jump to" : "Replay"} number check
            </button>
          </div>
          {!expanded && active >= 0 && (
            <div className="caption" key={active}>
              <b>{recording.lines[active].speaker === "agent" ? "Pukaar" : "Operator"}</b>{" "}
              {recording.lines[active].translation}
            </div>
          )}
          <ol id="script" hidden={!expanded} ref={script}>
            {recording.lines.map((line, index) => {
              const start = recording.lines[index - 1]?.at ?? 0;
              return (
                <li key={line.at} data-active={index === active}>
                  <button
                    onClick={() => jump(start)}
                    aria-label={`Play from ${clock(Math.floor(start))}`}
                  >
                    {clock(Math.floor(start))}
                  </button>
                  <div>
                    <strong>{line.speaker === "agent" ? "Pukaar" : "Operator"}</strong>
                    <p lang="hi">{line.text}</p>
                    <p>{line.translation}</p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </div>
  );
}
