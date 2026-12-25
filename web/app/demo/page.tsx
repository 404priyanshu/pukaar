"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { CallState, NumberCheck, Turn } from "@/lib/api";
import { type Levels, allowSound, meterRecording } from "@/lib/listen";
import { CallView } from "../calls/view";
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

  function play() {
    const sound = player.current!;
    allowSound();
    meter.current ??= meterRecording(sound);
    void sound.play();
  }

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
      <CallView call={callAt(time, playing, ended)} levels={levels} recorded>
        <div className="part intro">
          <h2>Hear a recorded call</h2>
          <p>
            A live call is not available right now, so this is a recording. Pukaar made this call to
            an AI helpline on 26 December 2026.
          </p>
          <button onClick={play}>Play the call</button>
        </div>
      </CallView>
      {!playing && !ended && time > 0 && (
        <button className="sound" onClick={play}>
          Go on
        </button>
      )}
    </>
  );
}
