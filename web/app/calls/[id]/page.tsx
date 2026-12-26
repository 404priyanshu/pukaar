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
import {
  IconAlertCircle,
  IconArrowRight,
  IconCheck,
  IconClock,
  IconCopy,
  IconLock,
  IconPhone,
  IconVolume,
} from "../../icons";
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
      <Hero
        title="Enter the passcode to see this call"
        eyebrow={
          <span className="status-badge">
            <IconLock size={13} />
            Protected call
          </span>
        }
      >
        <p className="hero-lead">
          Did you set up this call? Open it in the same tab, and you do not need a passcode.
        </p>
        <form onSubmit={unlock} className="studio-card unlock">
          <label className="passcode">
            <IconLock size={15} />
            <span className="sr-only">Passcode</span>
            <input
              required
              type="password"
              autoComplete="off"
              placeholder="Enter passcode"
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
          <button className="btn-primary">
            <span>Show the call</span>
            <IconArrowRight size={16} />
          </button>
          {passcode !== null && (
            <div className="banner banner-error" role="alert">
              <IconAlertCircle size={16} />
              <span>{error.message}</span>
            </div>
          )}
        </form>
      </Hero>
    );
  }
  if (error?.status === 404) {
    return (
      <Hero
        title="This call was not found"
        eyebrow={
          <span className="status-badge mono">
            <IconAlertCircle size={13} />
            404
          </span>
        }
      >
        <p className="hero-lead">Calls are deleted after a day, or when the server restarts.</p>
        <Link href="/" className="btn-primary">
          <span>Start again</span>
          <IconArrowRight size={16} />
        </Link>
      </Hero>
    );
  }
  if (call?.link_expired) {
    return (
      <Hero
        title="The operator link has expired"
        eyebrow={
          <span className="status-badge">
            <IconClock size={13} />
            Expired
          </span>
        }
      >
        <p className="hero-lead">Nobody joined within 30 minutes.</p>
        <Link href="/" className="btn-primary">
          <span>Start again</span>
          <IconArrowRight size={16} />
        </Link>
      </Hero>
    );
  }
  if (!call) {
    return (
      <Hero title="Loading…">
        <div className="loading-strip">
          <span className="eq-wave" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
          <p className="muted">Fetching the latest call status</p>
        </div>
        {error && (
          <div className="banner banner-error" role="alert">
            <IconAlertCircle size={16} />
            <span>{error.message} Trying again…</span>
          </div>
        )}
      </Hero>
    );
  }

  const started = call.status !== "waiting" && call.status !== "ringing";
  return (
    <>
      <CallView call={call} levels={call.is_demo ? levels : undefined}>
        {call.status === "ringing" ? (
          <div className="part intro">
            <div className="ring-visual" aria-hidden="true">
              <span className="ring-ripple" />
              <span className="ring-ripple delay" />
              <span className="ring-core">
                <IconPhone size={24} />
              </span>
            </div>
            <h2>The phone is ringing</h2>
            <p className="intro-lead">
              The conversation appears here when <strong>{call.contact}</strong> answers.
            </p>
          </div>
        ) : call.is_demo ? (
          <div className="part intro">
            <div className="duo-connecting" aria-hidden="true">
              <span className="connect-dot agent" />
              <span className="connect-track">
                <i />
              </span>
              <span className="connect-dot operator" />
            </div>
            <h2>Connecting the two voices…</h2>
            <p className="intro-lead">
              Pukaar is dialing the AI helpline. The live transcript starts as soon as they speak.
            </p>
          </div>
        ) : (
          <div className="part intro intro-setup">
            {call.contacts.length > 0 && (
              <PhoneCall id={id} contacts={call.contacts} problem={call.phone_problem} />
            )}
            <OperatorLink id={id} second={call.contacts.length > 0} />
          </div>
        )}
      </CallView>
      {call.is_demo && call.status !== "finished" && soundOff && (
        <button className="sound" onClick={turnSoundOn}>
          <IconVolume size={17} />
          <span>Turn on the sound</span>
        </button>
      )}
      {error && started && (
        <div className="toast-error" role="alert">
          <IconAlertCircle size={15} />
          <span>{error.message} Trying again…</span>
        </div>
      )}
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
    <section className="intro-block">
      <h2>Who should Pukaar call?</h2>
      <div className="contacts">
        {contacts.map((contact) => (
          <button
            key={contact}
            className="btn-primary"
            disabled={calling !== null}
            onClick={() => call(contact)}
          >
            <IconPhone size={16} />
            <span>{calling === contact ? "Calling…" : `Call ${contact}`}</span>
          </button>
        ))}
      </div>
      <p className="intro-note">
        This rings a real phone. Only call people who said yes to a test call.
      </p>
      {alert && (
        <div className="banner banner-error" role="alert">
          <IconAlertCircle size={16} />
          <span>{alert}</span>
        </div>
      )}
    </section>
  );
}

function OperatorLink({ id, second }: { id: string; second: boolean }) {
  const [copied, setCopied] = useState(false);
  const link = `${window.location.origin}/operator/${id}`;

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2500);
    return () => clearTimeout(timer);
  }, [copied]);

  return (
    <section className={second ? "intro-block has-divider" : "intro-block"}>
      <h2>
        {second ? "Or send an operator link" : "Send this link to the friend who plays the operator"}
      </h2>
      <div className="copy-bar">
        <label className="copy-input-wrap">
          <span className="sr-only">Operator link</span>
          <input
            readOnly
            className="mono"
            value={link}
            onFocus={(event) => event.target.select()}
          />
        </label>
        <button
          type="button"
          className={
            copied
              ? "copy-action is-copied"
              : second
                ? "copy-action is-quiet"
                : "copy-action"
          }
          onClick={() =>
            navigator.clipboard.writeText(link).then(
              () => setCopied(true),
              () => setCopied(false),
            )
          }
        >
          {copied ? <IconCheck size={16} /> : <IconCopy size={16} />}
          <span>{copied ? "Copied" : "Copy link"}</span>
        </button>
      </div>
      <p className="intro-note">
        <IconClock size={14} />
        <span>It works for one call, and expires after 30 minutes.</span>
      </p>
    </section>
  );
}
