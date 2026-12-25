"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  type CallState,
  callPhone,
  getCall,
  messageOf,
  savePasscode,
  savedCallKey,
  savedPasscode,
} from "@/lib/api";
import { type Listening, allowSound, listenToCall, soundIsOn } from "@/lib/listen";
import { Hero } from "../../sheet";
import { CallView } from "../view";

const SILENCE = { agent: 0, operator: 0 };

export default function CallPage() {
  const { id } = useParams<{ id: string }>();
  const [passcode, setPasscode] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [call, setCall] = useState<CallState | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const sound = useRef<Listening | null>(null);
  const [soundOff, setSoundOff] = useState(false);
  const router = useRouter();
  const isDemo = !!call?.is_demo && !call.result;

  useEffect(() => {
    if (!isDemo) return;
    const listening = listenToCall(id, savedCallKey(id), (heard) => {
      // The live call did not start. The recorded one always does.
      if (!heard) router.replace("/demo");
    });
    sound.current = listening;
    // The browser needs a moment to say whether it plays sound without a click.
    const timer = setTimeout(() => setSoundOff(!soundIsOn()), 600);
    return () => {
      clearTimeout(timer);
      listening.stop();
    };
  }, [id, isDemo, router]);

  const levels = useCallback(() => sound.current?.levels() ?? SILENCE, []);

  function turnSoundOn() {
    allowSound();
    setSoundOff(false);
  }

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      let next = 1500;
      try {
        const state = await getCall(id, passcode ?? savedPasscode());
        if (stopped) return;
        setCall(state);
        setError(null);
        if (state.status === "finished" || state.link_expired) return;
        if (state.status === "in_call") next = 700;
      } catch (problem) {
        if (stopped) return;
        const failure = problem instanceof ApiError ? problem : new ApiError(0, messageOf(problem));
        setError(failure);
        if (failure.status === 401 || failure.status === 404) return;
        next = 4000;
      }
      timer = setTimeout(poll, next);
    }
    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id, passcode]);

  if (error?.status === 401) {
    const unlock = (event: FormEvent) => {
      event.preventDefault();
      savePasscode(typed);
      setPasscode(typed);
    };
    return (
      <Hero title="Enter the passcode to see this call">
        <p>Did you set up this call? Open it in the same tab, and you do not need a passcode.</p>
        <form onSubmit={unlock} className="unlock">
          <label className="passcode">
            Passcode
            <input
              required
              type="password"
              autoComplete="off"
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
          {passcode !== null && <p role="alert">{error.message}</p>}
          <button>Show the call</button>
        </form>
      </Hero>
    );
  }
  if (error?.status === 404) {
    return (
      <Hero title="This call was not found">
        <p>Calls are deleted after a day, or when the server restarts.</p>
        <Link href="/">Start again</Link>
      </Hero>
    );
  }
  if (call?.link_expired) {
    return (
      <Hero title="The operator link has expired">
        <p>Nobody joined within 30 minutes.</p>
        <Link href="/">Start again</Link>
      </Hero>
    );
  }
  if (!call) {
    return (
      <Hero title="Loading…">
        {error && <p role="alert">{error.message} Trying again…</p>}
      </Hero>
    );
  }

  const started = call.status !== "waiting" && call.status !== "ringing";
  return (
    <>
      <CallView call={call} levels={call.is_demo ? levels : undefined}>
        {call.status === "ringing" ? (
          <div className="part intro">
            <h2>The phone is ringing</h2>
            <p>The conversation appears here when {call.contact} answers.</p>
          </div>
        ) : call.is_demo ? (
          <div className="part intro">
            <h2>Connecting the two voices…</h2>
          </div>
        ) : (
          <div className="part intro">
            {call.contacts.length > 0 && (
              <PhoneCall id={id} contacts={call.contacts} problem={call.phone_problem} />
            )}
            <OperatorLink id={id} second={call.contacts.length > 0} />
          </div>
        )}
      </CallView>
      {call.is_demo && call.status !== "finished" && soundOff && (
        <button className="sound" onClick={turnSoundOn}>
          Turn on the sound
        </button>
      )}
      {error && started && <p role="alert">{error.message} Trying again…</p>}
    </>
  );
}

function PhoneCall({
  id,
  contacts,
  problem,
}: {
  id: string;
  contacts: string[];
  problem: string | null;
}) {
  const [calling, setCalling] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function call(contact: string) {
    setCalling(contact);
    setError("");
    try {
      // The page shows the ringing as soon as it asks the server again.
      await callPhone(id, contact);
    } catch (failure) {
      setError(messageOf(failure));
      setCalling(null);
    }
  }

  const alert = error || (calling ? "" : problem);
  return (
    <>
      <h2>Who should Pukaar call?</h2>
      <div className="contacts">
        {contacts.map((contact) => (
          <button key={contact} disabled={calling !== null} onClick={() => call(contact)}>
            {calling === contact ? "Calling…" : `Call ${contact}`}
          </button>
        ))}
      </div>
      <p>This rings a real phone. Only call people who said yes to a test call.</p>
      {alert && <p role="alert">{alert}</p>}
    </>
  );
}

function OperatorLink({ id, second }: { id: string; second: boolean }) {
  const [copied, setCopied] = useState(false);
  const link = `${window.location.origin}/operator/${id}`;
  return (
    <>
      <h2>
        {second ? "Or send a link" : "Send this link to the friend who plays the operator"}
      </h2>
      <label className="copy">
        <span className="sr-only">Operator link</span>
        <input readOnly value={link} onFocus={(event) => event.target.select()} />
      </label>
      <button
        className={second ? "quiet" : undefined}
        onClick={() =>
          navigator.clipboard.writeText(link).then(
            () => setCopied(true),
            () => setCopied(false),
          )
        }
      >
        {copied ? "Copied" : "Copy the link"}
      </button>
      <p>It works for one call, and expires after 30 minutes.</p>
    </>
  );
}
