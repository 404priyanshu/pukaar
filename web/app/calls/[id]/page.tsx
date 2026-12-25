"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import {
  ApiError,
  type CallState,
  type Result,
  type Turn,
  callPhone,
  getCall,
  messageOf,
  savePasscode,
  savedPasscode,
} from "@/lib/api";
import { HINDI, webCode } from "@/lib/languages";
import { Field, FilledBrief, Hero, NumberRow, Sheet } from "../../sheet";

const STATUS_TEXT = {
  waiting: "Waiting for the operator to join",
  ringing: "Ringing",
  in_call: "On the call",
  writing_result: "Filling in the result",
  finished: "Finished",
};

export default function CallPage() {
  const { id } = useParams<{ id: string }>();
  const [passcode, setPasscode] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [call, setCall] = useState<CallState | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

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

  const { status, result } = call;
  const lang = call.language === HINDI ? undefined : webCode(call.language);
  const done = result?.status === "Done";
  const canPhone = call.contacts.length > 0;
  const title = result
    ? done
      ? "Complaint registered"
      : "Needs you"
    : status === "ringing"
      ? `Calling ${call.contact}`
      : status === "waiting" && canPhone
        ? "Ready to call"
        : STATUS_TEXT[status];
  const started = status !== "waiting" && status !== "ringing";
  return (
    <div className={started ? "call-first" : undefined}>
      <Sheet
        title={title}
        live={status === "in_call"}
        seconds={started ? call.seconds : undefined}
      >
        <div className="body">
          <FilledBrief brief={call.brief} lang={lang} />
          {result ? (
            <ResultPart result={result} lang={lang} />
          ) : status === "waiting" ? (
            <div className="part intro">
              {canPhone && (
                <PhoneCall id={id} contacts={call.contacts} problem={call.phone_problem} />
              )}
              <OperatorLink id={id} second={canPhone} />
            </div>
          ) : status === "ringing" ? (
            <div className="part intro">
              <h2>The phone is ringing</h2>
              <p>The conversation appears here when {call.contact} answers.</p>
            </div>
          ) : (
            <div className="part log" role="log" aria-label="Live transcript" tabIndex={0}>
              {call.transcript.length > 0 ? (
                <Transcript turns={call.transcript} lang={lang} />
              ) : (
                <p className="quiet-text">Waiting for the first words…</p>
              )}
            </div>
          )}
        </div>
        <NumberRow check={call.number_check} missing={!!result} />
      </Sheet>
      {error && <p role="alert">{error.message} Trying again…</p>}
    </div>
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

function Transcript({ turns, lang }: { turns: Turn[]; lang?: string }) {
  return (
    <ol className="transcript">
      {turns.map((turn, index) => (
        <li key={index} className={turn.speaker}>
          <strong>{turn.speaker === "agent" ? "Pukaar" : "Operator"}</strong>
          <span>
            <span lang="hi">{turn.text}</span>
            {turn.translation && (
              <span className="translation" lang={lang}>
                {turn.translation}
              </span>
            )}
          </span>
        </li>
      ))}
    </ol>
  );
}

function ResultPart({ result, lang }: { result: Result; lang?: string }) {
  const date =
    result.follow_up_date &&
    new Date(`${result.follow_up_date}T00:00:00`).toLocaleDateString(lang ?? "en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  return (
    <div className="part result">
      {result.reasons.length > 0 && (
        <div className="field">
          <span className="label">Please check</span>
          <ul className="red">
            {result.reasons.map((reason) => (
              <li key={reason} lang={lang}>
                {reason}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Field label="Follow up on">
        {date ? <p className="date" lang={lang}>{date}</p> : <p className="red">Not clear</p>}
      </Field>
      <Field label="Summary">
        <p lang={lang}>{result.summary}</p>
      </Field>
      <details>
        <summary>Read the full call</summary>
        {result.transcript.length === 0 && <p>Nobody spoke on this call.</p>}
        <Transcript turns={result.transcript} lang={lang} />
      </details>
      <Link href="/">Make another call</Link>
    </div>
  );
}
