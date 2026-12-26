"use client";

import { useState } from "react";
import type { CallState, NumberCheck, Turn } from "@/lib/api";
import { LiveDemo } from "../header";
import { Player, type Playback } from "../player";
import { CallView } from "../calls/view";
import recording from "./recording.json";

const NOTHING_YET: NumberCheck = {
  number: null,
  said: false,
  read_back: false,
  confirmed: false,
};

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
    seconds: ended ? Math.round(time) : Math.floor(time),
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
  const [playback, setPlayback] = useState<Playback>({
    time: 0,
    playing: false,
    ended: false,
  });
  const { time, playing, ended, levels } = playback;
  const [passcode, setPasscode] = useState("");

  return (
    <div className="demo">
      <Player onPlayback={setPlayback} />
      <CallView call={callAt(time, playing, ended)} levels={levels} recorded>
        <div className="part intro">
          <h2>Listen for the correction</h2>
          <p>
            Press play to hear Pukaar report a power cut to a simulated helpline. The operator
            switches two digits in the complaint number.
          </p>
          <p>Follow the conversation here in Hindi and English.</p>
        </div>
      </CallView>
      <details>
        <summary>Have a passcode? Try a live demo</summary>
        <div className="unlock">
          <label className="passcode">
            Passcode
            <input
              type="password"
              autoComplete="off"
              value={passcode}
              onChange={(event) => setPasscode(event.target.value)}
            />
          </label>
          <LiveDemo passcode={passcode} />
        </div>
      </details>
    </div>
  );
}
