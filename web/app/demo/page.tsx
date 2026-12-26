"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { CallState, NumberCheck, Turn } from "@/lib/api";
import { type Levels, allowSound, meterRecording } from "@/lib/listen";
import { CallView } from "../calls/view";
import { IconPause, IconPlay, IconRadio, IconRotateCcw } from "../icons";
import { clock } from "../sheet";
import recording from "./recording.json";

const NOTHING_YET: NumberCheck = {
  number: null,
  said: false,
  read_back: false,
  confirmed: false,
};
const SILENCE = { agent: 0, operator: 0 };

/** The recorded call as it was after this many seconds. */
function callAt(time: number, playing: boolean, ended: boolean): CallState {
  const transcript = recording.lines
    .filter(({ at }) => ended || at <= time)
    .map(({ speaker, text, translation, translatedAt }) => ({
      speaker: speaker as Turn["speaker"],
      text,
      translation: ended || translatedAt <= time ? translation : null,
    }));
  const check = recording.checks.findLast(({ at }) => at <= time)?.check ?? NOTHING_YET;
  return {
    status: ended ? "finished" : playing || time > 0 ? "in_call" : "waiting",
    link_expired: false,
    seconds: ended ? recording.seconds : Math.floor(time),
    language: recording.language,
    brief: recording.brief,
    transcript,
    number_check: ended ? recording.finalCheck : check,
    result: ended ? (recording.result as CallState["result"]) : null,
    contacts: [],
    contact: null,
    phone_problem: null,
    is_demo: true,
  };
}

export default function DemoPage() {
  const player = useRef<HTMLAudioElement>(null);
  const meter = useRef<(() => Levels) | null>(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [ended, setEnded] = useState(false);
  const levels = useCallback(() => meter.current?.() ?? SILENCE, []);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setTime(player.current?.currentTime ?? 0), 100);
    return () => clearInterval(timer);
  }, [playing]);

  function ensureMeter(sound: HTMLAudioElement) {
    allowSound();
    meter.current ??= meterRecording(sound);
  }

  function play() {
    const sound = player.current!;
    ensureMeter(sound);
    void sound.play();
  }

  function togglePlayback() {
    const sound = player.current!;
    if (playing) {
      sound.pause();
    } else {
      ensureMeter(sound);
      void sound.play();
    }
  }

  function replay() {
    const sound = player.current!;
    ensureMeter(sound);
    sound.currentTime = 0;
    setTime(0);
    setEnded(false);
    void sound.play();
  }

  function seek(event: React.MouseEvent<HTMLDivElement>) {
    const sound = player.current;
    if (!sound) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
    const target = ratio * recording.seconds;
    sound.currentTime = target;
    setTime(target);
    if (ended && target < recording.seconds - 0.1) setEnded(false);
  }

  const showDock = time > 0 || playing || ended;
  const progress = Math.min(100, Math.max(0, (ended ? 1 : time / recording.seconds) * 100));

  return (
    <>
      <audio
        ref={player}
        src="/demo/call.mp3"
        preload="auto"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setEnded(true)}
      />
      <CallView
        call={callAt(time, playing, ended)}
        levels={levels}
        recorded
        controls={
          showDock && (
            <div className="playback-dock" role="region" aria-label="Recording controls">
              <button
                type="button"
                className="dock-btn"
                onClick={ended ? replay : togglePlayback}
                aria-label={
                  ended ? "Replay recording" : playing ? "Pause recording" : "Resume recording"
                }
              >
                {ended ? (
                  <IconRotateCcw size={16} />
                ) : playing ? (
                  <IconPause size={16} />
                ) : (
                  <IconPlay size={16} />
                )}
              </button>
              <div
                className="dock-track"
                role="progressbar"
                aria-label="Playback progress"
                aria-valuemin={0}
                aria-valuemax={recording.seconds}
                aria-valuenow={Math.floor(ended ? recording.seconds : time)}
                onClick={seek}
              >
                <div className="dock-fill" style={{ width: `${progress}%` }} />
              </div>
              <span className="dock-time mono">
                {clock(ended ? recording.seconds : Math.floor(time))} / {clock(recording.seconds)}
              </span>
              {ended && (
                <button type="button" className="dock-replay-label" onClick={replay}>
                  Replay
                </button>
              )}
            </div>
          )
        }
      >
        <div className="part intro">
          <span className="status-badge">
            <IconRadio size={13} />
            Recorded Demo · 26 Dec 2026
          </span>
          <h2>Hear a recorded call</h2>
          <p className="intro-lead">
            A live call is not available right now, so this is a real recording. Pukaar made this
            call to an AI helpline on 26 December 2026.
          </p>
          <button type="button" className="btn-primary" onClick={play}>
            <IconPlay size={16} />
            <span>Play recorded call</span>
          </button>
        </div>
      </CallView>
    </>
  );
}
